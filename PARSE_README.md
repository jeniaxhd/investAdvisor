# Розбір запиту (investAdvisor)
1. `pip install -r requirements.txt`
2. Скопіюй `.env.example` у `.env` і встав свій ключ Anthropic.
3. `python -m investadvisor.parse "Хочу 3 хати біля Снини, бюджет 200 тис. євро"`
   або без тексту — програма спитає запит.
Результат — JSON: topic, parameters.{ключ: {value, quote}}, missing_fields,
clarifying_questions, ready_for_analysis. Формат і приклад — `investadvisor/schema.py`,
промпт для Claude — `investadvisor/prompt.py`.
Кожне заповнене поле повинно мати непорожню текстову цитату, яка дослівно
присутня в початковому запиті. Відповідь із вигаданою цитатою відхиляється.
Тести (без ключа): `python -m unittest discover tests`
