import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _embed_text(text, input_type):
    base_url = os.environ.get('INFERENCE_URL')
    api_key = os.environ.get('INFERENCE_KEY')
    model_id = os.environ.get('INFERENCE_MODEL_ID')
    if not base_url or not api_key or not model_id:
        raise RuntimeError('Incident embedding configuration is incomplete')

    payload = {
        'model': model_id,
        'input': [text],
        'input_type': input_type,
        'encoding_format': 'raw',
    }
    request = Request(
        base_url.rstrip('/') + '/v1/embeddings',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': 'Bearer {}'.format(api_key),
            'Content-Type': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        error_detail = exc.read().decode('utf-8', errors='replace').strip()
        error_detail = error_detail.replace(api_key, '[redacted]')
        error_detail = error_detail.replace(text, '[report text redacted]')
        if len(error_detail) > 1000:
            error_detail = error_detail[:1000] + '…'
        raise RuntimeError(
            'Incident embedding API returned HTTP {} {}: {}'.format(
                exc.code, exc.reason, error_detail or '(no response detail)'
            )
        ) from exc
    except URLError as exc:
        raise RuntimeError('Incident embedding connection failed: {}'.format(exc.reason)) from exc
    except TimeoutError as exc:
        raise RuntimeError('Incident embedding request timed out') from exc

    vector = result['data'][0]['embedding']
    if not isinstance(vector, list) or len(vector) != 1024:
        raise RuntimeError('Embedding API returned a vector with an unexpected size')
    return vector, model_id


def embed_incident_report(report):
    """Return a Cohere embedding for the searchable report text and model ID."""
    text = '\n'.join([
        'Category: {}'.format(report.category.name),
        'Title: {}'.format(report.title),
        'Description: {}'.format(report.description),
        'Impact: {}'.format(report.actual_impact or ''),
        'Immediate actions: {}'.format(report.immediate_actions or ''),
    ])
    return _embed_text(text, 'search_document')


def embed_incident_search_query(query):
    """Return an embedding for a semantic search query and model ID."""
    return _embed_text(query, 'search_query')
