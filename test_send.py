from posts.models import Post
from botmanager.models import BotUser

# Получаем последний пост
post = Post.objects.last()
print(f"Post: {post.title}")
print(f"Bot: {post.bot.name}")
print(f"Media files: {post.media_files.count()}")

# Получаем первого пользователя
user = BotUser.objects.first()
print(f"\nSending to user: {user.telegram_id}")

# Пробуем отправить
result = post.bot.send_post(user.telegram_id, post)
print(f"\nResult: {result}")
