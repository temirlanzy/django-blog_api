# Blog API

Django 5.2 blog: a REST API (DRF + JWT), Redis cache, Celery tasks, a seed command and an
admin panel built with [Django Unfold](https://unfoldadmin.com).

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements/dev.txt
```

Settings live in the `settings/` package. Variables are read from `settings/.env`
(copy `settings/.env.example` if the file is missing):

```
BLOG_ENV_ID=local
BLOG_REDIS_URL=redis://localhost:6379/0
```

## Run everything (Redis must be running)

```bash
docker run -d --name blog-redis -p 6379:6379 redis:7    # once; later: docker start blog-redis
python manage.py migrate
python manage.py seed
python manage.py createsuperuser
python manage.py runserver
celery -A settings worker --loglevel=info --pool=solo   # in a second terminal
```

`--pool=solo` is needed on Windows only. Admin: http://127.0.0.1:8000/admin/

## API

URLs have no `/` at the end. Everything is closed by default (`IsAuthenticated`); the endpoints
marked "everyone" open themselves.

### Users — `/api/auths/v1/`

| Method | URL                   | Who       | What it does                                              |
|--------|-----------------------|-----------|-----------------------------------------------------------|
| POST   | `/users/register`     | everyone  | Creates a user (201): id, email, first_name, last_name    |
| POST   | `/users/login`        | everyone  | Email + password. User in the body, tokens in the headers |
| POST   | `/token/refresh`      | everyone  | `{"refresh": "..."}` -> new access token in the header    |
| GET    | `/users/me`           | logged in | Your profile                                              |
| PATCH  | `/users/me`           | logged in | Changes `first_name` and `last_name`                      |

### Blog — `/api/blog/v1/`

| Method | URL                      | Who                 | What it does                                                    |
|--------|--------------------------|---------------------|-----------------------------------------------------------------|
| GET    | `/categories`            | everyone            | All categories, A -> Z (cached in Redis)                        |
| GET    | `/tags`                  | everyone            | All tags, A -> Z (cached in Redis)                              |
| GET    | `/posts`                 | everyone            | Published posts, newest first, 10 per page. `?category=<slug>`  |
| POST   | `/posts`                 | logged in           | Creates a post (201). The author is the current user            |
| GET    | `/posts/<id>`            | everyone            | One post. A draft: only for its author (others get 404)         |
| PATCH  | `/posts/<id>`            | the author          | Changes the post (403 for others)                               |
| DELETE | `/posts/<id>`            | the author or staff | Deletes the post (204)                                          |
| GET    | `/posts/<id>/comments`   | everyone            | Comments of a published post, oldest first                      |
| POST   | `/posts/<id>/comments`   | logged in           | Adds a comment `{"body": "..."}` (201), emails the post author  |

Status codes: 200 read/changed, 201 created, 204 deleted, 400 wrong data, 401 no/bad/old token,
403 not allowed, 404 not found (also another user's draft).

### How to get a token

1. Register: `POST /api/auths/v1/users/register` with `{"email": "...", "password": "..."}`.
2. Log in: `POST /api/auths/v1/users/login` with the same email and password.
   The tokens are in the **response headers** `X-Access-Token` and `X-Refresh-Token`
   (in Postman: the *Headers* tab of the answer, not *Body*).
3. Send the access token in every request: `Authorization: Bearer <access token>`.
4. The access token lives 15 minutes (then 401). Get a new one:
   `POST /api/auths/v1/token/refresh` with `{"refresh": "<refresh token>"}`
   -> the new access token is in the `X-Access-Token` header. The refresh token lives 1 day.

Users from the seed can log in too: the password is `SeedPass123!`.

### Postman

Import `docs/blog-api.postman_collection.json`. Run the requests from top to bottom: *Login* saves
the tokens into collection variables, *Create post* saves `post_id`. Base URL: `http://127.0.0.1:8000`.

## Redis

Redis is the cache (categories and tags, 10 minutes) and the Celery queue.

```bash
docker run -d --name blog-redis -p 6379:6379 redis:7
docker exec -it blog-redis redis-cli ping          # PONG
docker exec -it blog-redis redis-cli KEYS "*"      # :1:categories, :1:tags
docker exec -it blog-redis redis-cli TTL ":1:categories"
docker exec -it blog-redis redis-cli DEL ":1:categories"   # see a new category at once
```

If Redis is not running, `/categories` and `/tags` answer 500: start Redis first.

## Celery

When someone comments on a post, the task `send_new_comment_email` sends an email to the post
author (not for a comment on your own post). The email is only **printed in the worker terminal**
(console email backend, fake sender `noreply@blog.local`), nothing is really sent.

```bash
celery -A settings worker --loglevel=info --pool=solo
```

The worker shows `apps.blog.tasks.send_new_comment_email` in its `[tasks]` list. After you change
`tasks.py`, stop the worker (Ctrl+C) and start it again. If the worker is not running, tasks wait in
Redis and run when it starts. If Redis is down, the comment is still saved (201) and the error is logged.

## Seeding

`python manage.py seed` fills users, categories, tags, posts and comments with fake data (Faker).
All users get the same password: `SeedPass123!` (constant `SEED_PASSWORD`).

| Argument     | Default | Description                                      |
|--------------|---------|--------------------------------------------------|
| `--users`    | 20      | Number of users to create                        |
| `--posts`    | 100     | Number of posts to create                        |
| `--comments` | 500     | Number of comments to create                     |
| `--clear`    | off     | Delete existing data first (superusers are kept) |

```
$ python manage.py seed --users 50 --posts 300 --comments 1500
Users: 50 created
Categories: 8 created
Tags: 20 created
Posts: 300 created
Comments: 1500 created
Done in 0.58 seconds
```

## Admin

Unfold admin: custom sidebar with a drafts badge, environment badge, Cmd/Ctrl+K search, tabs on the
post list, dashboard (cards, bar chart, progress bars, top authors), filters, actions, WYSIWYG editor,
inline comments. Screenshots are in `docs/screenshots/`:
`dashboard.png`, `post-list.png`, `post-edit.png`, `user-list.png`.

## Tests and linter

```bash
python manage.py test      # no Redis or worker needed (local cache, Celery runs tasks at once)
ruff check .
```

To count SQL queries (N+1 check) set `SQL_LOGGING = True` in `settings/local.py`.
