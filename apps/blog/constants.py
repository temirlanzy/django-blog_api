"""Constants of the blog API."""

POSTS_PAGE_SIZE = 10

CACHE_TIMEOUT_SECONDS = 10 * 60
CATEGORIES_CACHE_KEY = "categories"
TAGS_CACHE_KEY = "tags"

# A post id has at most this many digits (a longer number cannot exist: answer 404).
POST_ID_MAX_DIGITS = 18
POST_NOT_FOUND_MESSAGE = "Post not found."
