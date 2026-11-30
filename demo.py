"""Сценарий лабораторной для работающего сервера. Только стандартная библиотека."""
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = 'http://127.0.0.1:8000'


def request(method, path, payload=None, expected=200):
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(BASE_URL + path, data=body, method=method,
                  headers={'Content-Type': 'application/json'})
    try:
        response = urlopen(req, timeout=10)
    except HTTPError as exc:
        response = exc
    with response:
        code, raw = response.status, response.read()
    assert code == expected, (method, path, code, raw)
    print(f'{method} {path}: {code}')
    return json.loads(raw) if raw else None


def main():
    ids = []
    try:
        for priority in ('high', 'low', 'urgent', 'normal'):
            ticket = request('POST', '/tickets', {'title': f'Тест {priority}',
                             'priority': priority}, expected=201)
            ids.append(ticket['id'])
        page = request('GET', '/tickets?sort_by=priority&order=asc&page_size=20')
        ranks = {'low': 0, 'normal': 1, 'high': 2, 'urgent': 3}
        values = [ranks[t['priority']] for t in page['items']]
        assert values == sorted(values)
        page = request('GET', '/tickets?sort_by=created_at&order=desc')
        assert [t['created_at'] for t in page['items']] == sorted(
            [t['created_at'] for t in page['items']], reverse=True)
        page = request('GET', '/tickets?page=2&page_size=2')
        assert page['page'] == 2 and page['page_size'] == 2 and len(page['items']) == 2
        path = f'/tickets/{ids[0]}'
        assert request('GET', path)['id'] == ids[0]
        assert request('PATCH', path, {'status': 'in_progress', 'assignee': 'Анна'})['status'] == 'in_progress'
        assert 'detail' in request('PATCH', path, {'status': 'closed'}, expected=409)
        request('DELETE', path, expected=204)
        ids.pop(0)
        assert 'detail' in request('GET', path, expected=404)
        print('Сценарий лабораторной пройден')
    finally:
        for ticket_id in ids:
            request('DELETE', f'/tickets/{ticket_id}', expected=204)


if __name__ == '__main__':
    main()
