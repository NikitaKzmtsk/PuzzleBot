import requests
import json

class TelegramBotAPI:
    def __init__(self, token):
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
    
    def send_message(self, chat_id, text, reply_markup=None, protect_content=False):
        url = f"{self.base_url}/sendMessage"
        payload = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML',
            'protect_content': protect_content
        }
        
        if reply_markup:
            payload['reply_markup'] = json.dumps(reply_markup)
        
        response = requests.post(url, json=payload)
        return response.json()
    
    def send_photo(self, chat_id, photo_url, caption=None, reply_markup=None, protect_content=False):
        url = f"{self.base_url}/sendPhoto"
        payload = {
            'chat_id': chat_id,
            'photo': photo_url,
            'protect_content': protect_content
        }
        
        if caption:
            payload['caption'] = caption
            payload['parse_mode'] = 'HTML'
        
        if reply_markup:
            payload['reply_markup'] = json.dumps(reply_markup)
        
        response = requests.post(url, json=payload)
        return response.json()
    
    def create_inline_keyboard(self, buttons):
        """Создает inline клавиатуру для кнопок"""
        keyboard = []
        current_row = []
        
        for button in buttons:
            if button.button_type == 'url':
                current_row.append({
                    'text': button.text,
                    'url': button.url
                })
            elif button.button_type == 'reaction':
                current_row.append({
                    'text': button.text,
                    'callback_data': f'reaction_{button.id}'
                })
            elif button.button_type == 'payment':
                current_row.append({
                    'text': f"{button.text} - {button.payment_amount}₽",
                    'pay': True
                })
            
            if len(current_row) >= 2:  # Максимум 2 кнопки в ряду
                keyboard.append(current_row)
                current_row = []
        
        if current_row:
            keyboard.append(current_row)
        
        return {'inline_keyboard': keyboard}