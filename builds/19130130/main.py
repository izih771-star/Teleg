from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
import random

class JokeApp(App):
    def build(self):
        self.title = "Генератор шуток"
        
        # Список шуток
        self.jokes = [
            "Почему программисты не любят природу? Там слишком много багов.",
            "Шел медведь по лесу, видит — машина горит. Сел в нее и сгорел.",
            "— Пап, а что такое альтернативная точка зрения? — Это когда ты считаешь, что у тебя все хорошо, а жена — что ты бездельник.",
            "Встречаются два программиста: — Как дела? — Да как в репозитории: то смержить не могут, то конфликты.",
            "Объявление: Куплю антивирус Касперского. Дорого. Срочно. А то он сам себя боится и удаляет Windows."
        ]

        layout = BoxLayout(orientation='vertical', padding=30, spacing=20)

        # Заголовок
        self.header_label = Label(
            text="Случайная шутка",
            font_size=28,
            size_hint=(1, 0.2),
            halign='center',
            valign='middle'
        )
        # Исправление выравнивания текста в Label
        self.header_label.bind(size=self.header_label.setter('text_size'))
        layout.add_widget(self.header_label)

        # Текст шутки
        self.joke_label = Label(
            text="Нажми кнопку, чтобы посмеяться!",
            font_size=18,
            size_hint=(1, 0.4),
            halign='center',
            valign='middle',
            text_size=(300, None)
        )
        self.joke_label.bind(size=lambda s, w: setattr(s, 'text_size', (w - 20, None)))
        layout.add_widget(self.joke_label)

        # Кнопка генерации
        btn_joke = Button(
            text="Еще шутку!",
            font_size=20,
            size_hint=(1, 0.15),
            background_color=(0.1, 0.6, 0.8, 1)
        )
        btn_joke.bind(on_press=self.show_new_joke)
        layout.add_widget(btn_joke)

        # Поле для добавления своей шутки
        self.new_joke_input = TextInput(
            hint_text="Введите свою шутку...",
            size_hint=(1, 0.15),
            multiline=False
        )
        layout.add_widget(self.new_joke_input)

        # Кнопка добавления
        btn_add = Button(
            text="Добавить в базу",
            font_size=18,
            size_hint=(1, 0.15),
            background_color=(0.2, 0.7, 0.3, 1)
        )
        btn_add.bind(on_press=self.add_joke)
        layout.add_widget(btn_add)

        return layout

    def show_new_joke(self, instance):
        if self.jokes:
            self.joke_label.text = random.choice(self.jokes)

    def add_joke(self, instance):
        new_text = self.new_joke_input.text.strip()
        if new_text:
            self.jokes.append(new_text)
            self.joke_label.text = f"Шутка добавлена!\n\n{new_text}"
            self.new_joke_input.text = ""

if __name__ == '__main__':
    JokeApp().run()
