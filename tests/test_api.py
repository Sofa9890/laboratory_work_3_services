from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from src.config import Settings, get_settings
from src.dependencies import get_repository
from src.main import app
from src.repository import TicketRepository
from src.schemas import ALLOWED_TRANSITIONS, Priority, Ticket, TicketStatus

@pytest.fixture
def repository():
    return TicketRepository()

@pytest.fixture
def client(repository):
    app.dependency_overrides[get_repository] = lambda: repository
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()

def create(client, **fields):
    response = client.post('/tickets', json={'title': 'Принтер', **fields})
    assert response.status_code == 201
    return response.json()

def test_lifecycle(client):
    original = create(client, description='Ошибка', assignee='Анна')
    assert original['status'] == 'open' and original['priority'] == 'normal'
    assert datetime.fromisoformat(original['created_at']).tzinfo is not None
    assert client.get('/tickets/1').json() == original
    assert client.patch('/tickets/1', json={'status': 'in_progress'}).status_code == 200
    response = client.patch('/tickets/1', json={'status': 'closed', 'description': 'Не сохранять'})
    assert response.status_code == 409 and isinstance(response.json()['detail'], str)
    assert client.get('/tickets/1').json()['description'] == 'Ошибка'
    response = client.patch('/tickets/1', json={'description': None, 'assignee': None, 'priority': 'urgent'})
    assert response.status_code == 200
    assert response.json()['description'] is None and response.json()['assignee'] is None
    for target in ('resolved', 'closed'):
        assert client.patch('/tickets/1', json={'status': target}).status_code == 200
    response = client.delete('/tickets/1')
    assert response.status_code == 204 and response.content == b''
    for method in ('get', 'delete', 'patch'):
        response = getattr(client, method)('/tickets/1', **({'json': {}} if method == 'patch' else {}))
        assert response.status_code == 404 and 'detail' in response.json()
    assert create(client)['id'] > 1

@pytest.mark.parametrize('current', list(TicketStatus))
@pytest.mark.parametrize('target', list(TicketStatus))
def test_transitions(client, repository, current, target):
    repository.add(Ticket(id=1, title='Тест', description=None, assignee=None,
        priority=Priority.normal, status=current, created_at=datetime.now(timezone.utc)))
    response = client.patch('/tickets/1', json={'status': target.value})
    allowed = target in ALLOWED_TRANSITIONS[current]
    assert response.status_code == (200 if allowed else 409)
    assert repository.get(1).status == (target if allowed else current)

@pytest.mark.parametrize('order', ['asc', 'desc'])
def test_sorting(client, repository, order):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for i, priority in enumerate(['high', 'low', 'urgent', 'normal']):
        data = create(client, priority=priority)
        ticket = repository.get(data['id'])
        ticket.created_at = base + timedelta(seconds=i)
        repository.update(ticket)
    result = client.get('/tickets', params={'sort_by': 'priority', 'order': order}).json()
    expected = ['low', 'normal', 'high', 'urgent']
    assert [t['priority'] for t in result['items']] == (expected if order == 'asc' else expected[::-1])
    expected_ids = [1, 2, 3, 4] if order == 'asc' else [4, 3, 2, 1]
    result = client.get('/tickets', params={'order': order}).json()
    assert [t['id'] for t in result['items']] == expected_ids
    page = client.get('/tickets', params={'order': order, 'page': 2, 'page_size': 2}).json()
    assert [t['id'] for t in page['items']] == expected_ids[2:]
    assert (page['total'], page['page'], page['page_size']) == (4, 2, 2)
    assert client.get('/tickets?page=100').json()['items'] == []

def test_settings(client):
    for i in range(25):
        create(client, title=str(i))
    page = client.get('/tickets').json()
    assert page['total'] == 25 and page['page_size'] == 5 and len(page['items']) == 5
    page = client.get('/tickets?page_size=100').json()
    assert page['page_size'] == 20 and len(page['items']) == 20
    app.dependency_overrides[get_settings] = lambda: Settings(default_page_size=2, max_page_size=3)
    assert client.get('/tickets').json()['page_size'] == 2
    assert client.get('/tickets?page_size=8').json()['page_size'] == 3

@pytest.mark.parametrize('query', ['sort_by=title', 'order=up', 'page=0', 'page_size=0', 'page=abc', 'page_size=-1'])
def test_bad_query(client, query):
    assert client.get('/tickets?' + query).status_code == 422

@pytest.mark.parametrize('payload', [{}, {'title': ''}, {'title': 'x', 'priority': 'critical'}])
def test_bad_create(client, payload):
    assert client.post('/tickets', json=payload).status_code == 422

@pytest.mark.parametrize('changes', [{'priority': None}, {'status': None}, {'priority': 'critical'}, {'status': 'unknown'}])
def test_bad_update(client, changes):
    original = create(client)
    assert client.patch('/tickets/1', json=changes).status_code == 422
    assert client.get('/tickets/1').json() == original

def test_patch_fields(client):
    original = create(client)
    for changes in ({}, {'id': 42, 'title': 'Другой', 'created_at': '2000-01-01'}):
        response = client.patch('/tickets/1', json=changes)
        assert response.status_code == 200 and response.json() == original

def test_empty(client):
    assert client.get('/tickets').json() == {'items': [], 'total': 0, 'page': 1, 'page_size': 5}

def test_repository_copies(repository):
    ticket = Ticket(id=1, title='Исходный', description=None, assignee=None,
        priority=Priority.low, status=TicketStatus.open, created_at=datetime.now(timezone.utc))
    repository.add(ticket)
    ticket.title = 'Внешняя правка'
    repository.get(1).title = 'Правка копии'
    repository.list_all()[0].title = 'Правка списка'
    assert repository.get(1).title == 'Исходный'

def test_metadata(client):
    schema = client.get('/openapi.json').json()
    for path, method, code in [('/tickets', 'post', '201'), ('/tickets', 'get', '200'),
        ('/tickets/{ticket_id}', 'get', '200'), ('/tickets/{ticket_id}', 'patch', '200'),
        ('/tickets/{ticket_id}', 'delete', '204')]:
        operation = schema['paths'][path][method]
        assert operation['summary'] and operation['tags'] == ['tickets']
        assert code in operation['responses']
        if code != '204':
            assert 'application/json' in operation['responses'][code]['content']
