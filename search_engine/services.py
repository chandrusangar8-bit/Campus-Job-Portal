import logging
from django.conf import settings
from django.db.models import Q
from elasticsearch import Elasticsearch
from jobs.models import JobPost

logger = logging.getLogger(__name__)


def get_es_client():
    """Return a configured Elasticsearch client instance."""
    es_url = getattr(settings, "ELASTICSEARCH_URL", "http://localhost:9200")
    return Elasticsearch(es_url, request_timeout=2)


def index_job_post(job: JobPost) -> bool:
    """Index or update a single JobPost document in Elasticsearch."""
    index_name = getattr(settings, "ELASTICSEARCH_JOB_INDEX", "campus_jobs")
    doc = {
        "id": job.id,
        "title": getattr(job, "title", ""),
        "description": getattr(job, "description", ""),
        "location": getattr(job, "location", ""),
        "job_type": getattr(job, "job_type", ""),
        "required_skills": getattr(job, "required_skills", ""),
        "company_name": getattr(getattr(job, "employer", None), "company_name", ""),
        "is_active": getattr(job, "is_active", True),
    }
    try:
        client = get_es_client()
        client.index(index=index_name, id=str(job.id), document=doc)
        return True
    except Exception as exc:
        logger.debug("Elasticsearch index skipped for job %s: %s", job.id, exc)
        return False


def _orm_fallback_search(query: str = "", location: str = "", job_type: str = "", skill: str = ""):
    """Filter active JobPost records using Django ORM."""
    qs = JobPost.objects.all()
    model_fields = {f.name for f in JobPost._meta.get_fields()}

    if "is_active" in model_fields:
        qs = qs.filter(is_active=True)

    if query:
        q_filter = Q(title__icontains=query) | Q(description__icontains=query)
        if "required_skills" in model_fields:
            q_filter |= Q(required_skills__icontains=query)
        if "location" in model_fields:
            q_filter |= Q(location__icontains=query)
        qs = qs.filter(q_filter)

    if location and "location" in model_fields:
        qs = qs.filter(location__icontains=location)

    if job_type and "job_type" in model_fields:
        qs = qs.filter(job_type__iexact=job_type)

    if skill and "required_skills" in model_fields:
        qs = qs.filter(required_skills__icontains=skill)

    return qs.distinct()


def search_jobs(query: str = "", location: str = "", job_type: str = "", skill: str = ""):
    """Search jobs via Elasticsearch first, falling back cleanly to Django ORM."""
    index_name = getattr(settings, "ELASTICSEARCH_JOB_INDEX", "campus_jobs")
    es_filters = []
    must_clauses = []

    if query:
        must_clauses.append(
            {
                "multi_match": {
                    "query": query,
                    "fields": ["title^3", "required_skills^2", "description", "location", "company_name"],
                    "fuzziness": "AUTO",
                }
            }
        )

    if location:
        es_filters.append({"match_phrase": {"location": location}})

    if job_type:
        es_filters.append({"term": {"job_type.keyword": job_type}})

    if skill:
        es_filters.append({"match": {"required_skills": skill}})

    try:
        client = get_es_client()
        if not client.ping():
            raise ConnectionError("Elasticsearch ping failed")

        es_query = {
            "bool": {
                "must": must_clauses if must_clauses else [{"match_all": {}}],
                "filter": es_filters,
            }
        }
        response = client.search(index=index_name, query=es_query, size=100)
        hits = response.get("hits", {}).get("hits", [])
        job_ids = [int(hit["_source"]["id"]) for hit in hits if "_source" in hit and "id" in hit["_source"]]

        if not job_ids and not (query or location or job_type or skill):
            return _orm_fallback_search(query, location, job_type, skill)

        preserved_order = {job_id: idx for idx, job_id in enumerate(job_ids)}
        qs = _orm_fallback_search(query="", location="", job_type="", skill="").filter(id__in=job_ids)
        return sorted(qs, key=lambda item: preserved_order.get(item.id, len(preserved_order)))

    except Exception as exc:
        logger.debug("Using Django ORM fallback for job search: %s", exc)
        return _orm_fallback_search(query, location, job_type, skill)