"""Background tasks (run by the Celery worker)."""

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Comment

logger = logging.getLogger(__name__)


@shared_task
def send_new_comment_email(comment_id: int) -> None:
    """Email the author of a post about a new comment (printed to the terminal locally)."""
    comment = Comment.objects.select_related("author", "post__author").filter(pk=comment_id).first()
    if comment is None:  # the comment was deleted before the worker took the task
        logger.warning("Comment %s does not exist, no email sent.", comment_id)
        return

    post = comment.post
    if comment.author_id == post.author_id:  # a comment on your own post: no email
        return

    commenter = comment.author.get_full_name() or comment.author.email
    # A new line in the subject would make send_mail() fail.
    title = " ".join(post.title.split())
    send_mail(
        subject=f'New comment on "{title}"',
        message=f"{commenter} wrote a comment:\n\n{comment.body}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[post.author.email],
    )
