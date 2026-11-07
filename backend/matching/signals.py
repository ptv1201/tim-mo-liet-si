from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from community.models import Comment, Post

from .models import Extraction, MatchItem, SourceType


@receiver(post_delete, sender=Post)
def _drop_post_extraction(sender, instance, **kwargs):
    Extraction.objects.filter(source_type=SourceType.POST, source_id=instance.pk).delete()


@receiver(post_delete, sender=Comment)
def _drop_comment_extraction(sender, instance, **kwargs):
    Extraction.objects.filter(source_type=SourceType.COMMENT, source_id=instance.pk).delete()
    # Hồ sơ của bài có thể đổi khi mất bình luận: lần quét sau sẽ dựng lại
    Post.objects.filter(pk=instance.post_id).update(updated_at=timezone.now())
