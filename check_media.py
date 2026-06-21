from posts.models import PostMedia, Post

print(f"PostMedia count: {PostMedia.objects.count()}")
print(f"Posts count: {Post.objects.count()}")

print("\nPosts:")
for post in Post.objects.all()[:5]:
    media_count = post.media_files.count()
    print(f"  - Post #{post.id}: {post.title} - {media_count} media files")
    for media in post.media_files.all():
        print(f"    * {media.media_type}: {media.file.name}")
