<p align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/cover-phone-dark.webp">
  <source media="(prefers-reduced-motion: reduce) and (max-width: 600px)" srcset="docs/cover-phone-light.webp">
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/cover-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/cover-light.webp">
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/cover-phone-dark-move.webp">
  <source media="(max-width: 600px)" srcset="docs/cover-phone-light-move.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/cover-dark-move.webp">
  <img src="docs/cover-light-move.webp" width="100%" alt="Парсер Wildberries в Excel: магазин конкурента по полочкам. Кружки стоят на стеллаже, каждая полка переходит в строку таблицы с артикулом, названием, ценой и остатком. И отзывы о товаре без регистрации.">
</picture>
</p>

<p align="center"><a href="https://github.com/mpdata-dev/wildberries-parser#установка"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/b-ustanovit-dark.webp"><img src="docs/b-ustanovit-light.webp" width="156" alt="Установить"></picture></a> <a href="https://github.com/mpdata-dev/wildberries-parser#отзывы-о-товаре"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/b-otzyvy-dark.webp"><img src="docs/b-otzyvy-light.webp" width="156" alt="Отзывы"></picture></a> <a href="https://github.com/mpdata-dev/wildberries-parser#что-поменялось-за-день"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/b-izmeneniya-dark.webp"><img src="docs/b-izmeneniya-light.webp" width="156" alt="Изменения"></picture></a> <a href="examples/magazin-primer.xlsx"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/b-primer-dark.webp"><img src="docs/b-primer-light.webp" width="156" alt="Файл-пример"></picture></a></p>

<h1 align="center">Парсер Wildberries в&nbsp;Excel</h1>

<p align="center">Дайте ссылку на магазин конкурента, и парсер сложит все его товары в Excel: цены, остатки, рейтинг.</p>

## Скачать первый магазин

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-pervy-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-pervy-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-pervy-dark.webp">
  <img src="docs/p-pervy-light.webp" width="100%" alt="">
</picture>
</p>

```bash
uvx wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx
```

Вставьте это в PowerShell или «Терминал». Первый раз? [Сначала установка](https://github.com/mpdata-dev/wildberries-parser#установка).

До запуска парсер скажет, сколько кредитов может уйти. Магазин на 500 товаров обойдётся в 5–6 кредитов.

Карточка и отзывы собираются без ключа, для магазина и цен он нужен.

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/shagi-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/shagi-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/shagi-dark.webp">
  <img src="docs/shagi-light.webp" width="100%" alt="Три шага: скопируйте ссылку на магазин, вставьте её в команду, откройте таблицу magazin.xlsx.">
</picture>
</p>

## Магазин целиком

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-magazin-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-magazin-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-magazin-dark.webp">
  <img src="docs/p-magazin-light.webp" width="100%" alt="">
</picture>
</p>

Первый запуск соберёт лист «Товары», завтрашний добавит рядом «Изменения». В таблице до 6&nbsp;000 товаров, у каждого фото, цена, остаток и рейтинг:

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/tovary-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/tovary-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/tovary-dark.webp">
  <img src="docs/tovary-light.webp" width="100%" alt="Таблица magazin.xlsx, лист «Товары»: фото кружек, названия, цена, цена с WB Кошельком, остаток, рейтинг и число отзывов.">
</picture>
</p>

Цены, остатки и доставка показаны для Москвы. Магазин больше 6&nbsp;000 товаров соберите по частям, добавив к ссылке слова: `https://www.wildberries.ru/seller/592198?search=кружка`.

## Что поменялось за день

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-izmeneniya-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-izmeneniya-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-izmeneniya-dark.webp">
  <img src="docs/p-izmeneniya-light.webp" width="100%" alt="">
</picture>
</p>

Запустите ту же команду завтра. Парсер сравнит магазин с прошлой таблицей и покажет разницу на листе «Изменения»:

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/izmeneniya-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/izmeneniya-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/izmeneniya-dark.webp">
  <img src="docs/izmeneniya-light.webp" width="100%" alt="Полка с кружками и ценниками: две подешевели на 20 и 15 процентов, одна подорожала на 20, одна новая, на месте двух пропавших остались силуэты.">
</picture>
</p>

Пропавший товар закончился или снят с продажи.

Поставьте команду в расписание, и каждое утро таблица будет готова.

<details>
<summary><b>Расписание на Windows</b></summary>
<br>

Откройте «Планировщик заданий», нажмите «Создать простую задачу» и дайте ей имя. Выберите «Ежедневно», 8:00, «Запустить программу» и заполните три поля:

| Поле | Что вписать |
|---|---|
| Программа или сценарий | `%USERPROFILE%\.local\bin\uvx.exe` |
| Добавить аргументы | `wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx` |
| Рабочая папка | `%USERPROFILE%` |

Проверьте сразу: найдите задачу в библиотеке планировщика, нажмите на неё правой кнопкой и выберите «Выполнить». Файл `magazin.xlsx` появится в вашей папке пользователя. Если его нет, перезагрузите компьютер.

В восемь утра компьютер должен быть включён и не в спящем режиме, нужно ещё войти в систему. Ноутбук поставьте на зарядку. Закройте `magazin.xlsx` в Excel.

</details>

<details>
<summary><b>Расписание на macOS и Linux</b></summary>
<br>

Вставьте в терминал одну команду, сохранённый ключ она подставит сама:

```bash
(crontab -l 2>/dev/null; echo "0 8 * * * cd ~ && MPDATA_API_KEY=$MPDATA_API_KEY ~/.local/bin/uvx wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx") | crontab -
```

Файл `magazin.xlsx` будет в домашней папке. В восемь утра компьютер должен быть включён и не в спящем режиме, а файл закрыт. Чтобы отменить запуск, удалите эту строку в `crontab -e`.

</details>

## Отзывы о товаре

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-otzyvy-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-otzyvy-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-otzyvy-dark.webp">
  <img src="docs/p-otzyvy-light.webp" width="100%" alt="">
</picture>
</p>

Дайте ссылку на товар. Ключ для этого не нужен.

```bash
uvx wildberries-parser https://www.wildberries.ru/catalog/141217830/detail.aspx
```

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/otzyvy-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/otzyvy-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/otzyvy-dark.webp">
  <img src="docs/otzyvy-light.webp" width="100%" alt="Большая кружка, к ней на верёвках привязаны бирки с отзывами: «Кружка плотная, дошла целой», «Цвет темнее, чем на фото», «Ручка маленькая». Ниже столбцы листа «Отзывы».">
</picture>
</p>

У популярного товара Wildberries отдаёт часть отзывов, парсер напишет, сколько прочитал из скольких. На листе «Характеристики» всё, что продавец указал в карточке.

## Что ещё можно скачать

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-eshche-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-eshche-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-eshche-dark.webp">
  <img src="docs/p-eshche-light.webp" width="100%" alt="">
</picture>
</p>

| Что | Команда | Ключ |
|---|---|---|
| Товары из поиска | `uvx wildberries-parser "кружка керамическая"` | нужен |
| Товары бренда | `uvx wildberries-parser https://www.wildberries.ru/brands/312164862` | нужен |
| Сразу несколько товаров | `uvx wildberries-parser 141217830 152540730` | для цены и остатка |
| Один товар на экране, без файла | `uvx wildberries-parser 141217830 --peek` | для цены и остатка |

В конце парсер пишет, что собрал и сколько потратил:

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/zapusk-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/zapusk-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/zapusk-dark.webp">
  <img src="docs/zapusk-light.webp" width="100%" alt="Терминал после команды: готово, 45 товаров, это весь магазин, подешевели 3, подорожали 2, новые 1, пропали 2, потрачен 1 кредит.">
</picture>
</p>

## Установка

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-ustanovka-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-ustanovka-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-ustanovka-dark.webp">
  <img src="docs/p-ustanovka-light.webp" width="100%" alt="">
</picture>
</p>

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/gde-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/gde-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/gde-dark.webp">
  <img src="docs/gde-light.webp" width="100%" alt="Запуск: Windows, macOS, Linux. Таблица открывается в Excel, Google Таблицах и LibreOffice.">
</picture>
</p>

Поставьте `uv`, сохраните ключ и скачайте первый магазин. Нужен ключ [MPData](https://mpdata.dev/?utm_source=github&utm_medium=readme&utm_content=wildberries-parser), это наш сервис: 1&nbsp;000 кредитов в месяц бесплатно, без карты.

Для карточки и отзывов ключ не нужен, второй шаг пропустите.

<details open>
<summary><b>Windows</b></summary>
<br>

1. Откройте PowerShell и поставьте `uv`, он сам скачает подходящий Python:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. [Создайте ключ](https://app.mpdata.dev/keys?new=1&utm_source=github&utm_medium=readme&utm_content=wildberries-parser) и сохраните его:

   ```powershell
   setx MPDATA_API_KEY "ваш ключ"
   ```

3. Закройте окно, откройте новое и скачайте магазин:

   ```powershell
   uvx wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx
   ```

</details>

<details>
<summary><b>macOS и Linux</b></summary>
<br>

1. Откройте программу «Терминал» и поставьте `uv`, он сам скачает подходящий Python:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. [Создайте ключ](https://app.mpdata.dev/keys?new=1&utm_source=github&utm_medium=readme&utm_content=wildberries-parser) и сохраните его. На macOS:

   ```bash
   echo 'export MPDATA_API_KEY="ваш ключ"' >> ~/.zshrc
   ```

   На Linux:

   ```bash
   echo 'export MPDATA_API_KEY="ваш ключ"' >> ~/.bashrc
   ```

3. Закройте окно, откройте новое и скачайте магазин:

   ```bash
   uvx wildberries-parser https://www.wildberries.ru/seller/592198 -o magazin.xlsx
   ```

</details>

## Настройка

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-nastroyka-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-nastroyka-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-nastroyka-dark.webp">
  <img src="docs/p-nastroyka-light.webp" width="100%" alt="">
</picture>
</p>

Все параметры покажет `uvx wildberries-parser --help`. Чаще нужны эти:

| Параметр | Что делает |
|---|---|
| `-o`, `--output` | Имя файла `.xlsx`. Без него составится из запроса |
| `-n`, `--limit` | Сколько товаров собрать. По умолчанию магазин целиком, из поиска и бренда 100 |
| `--peek` | Показать один товар на экране, файл не писать |
| `-y`, `--yes` | Не спрашивать согласия на расход больше 100 кредитов |

Если в файле есть ваши листы, парсер его не тронет и попросит другое имя. На листе «Изменения» последнее сравнение. Чтобы сохранить вчерашнее, скопируйте файл перед запуском.

## Что в таблице

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-tablica-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-tablica-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-tablica-dark.webp">
  <img src="docs/p-tablica-light.webp" width="100%" alt="">
</picture>
</p>

| Столбец | Что в нём |
|---|---|
| Цена, ₽ | Для всех. Рядом цена с WB Кошельком и зачёркнутая |
| Остаток | Меньше 30 штук ровно, дальше «не меньше». Меняется и от продаж, и от поставок |
| Рейтинг, Отзывов | Как на карточке товара |
| Доставка, ч | До Москвы |
| Реклама | В поиске: товар стоит на оплаченном месте |
| Не по запросу | В поиске: товар добавил Wildberries, когда подходящих мало |

На листе «О сборе» записано, что и когда собрали и весь ли это магазин.

## Если не получилось

<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/p-oshibka-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/p-oshibka-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/p-oshibka-dark.webp">
  <img src="docs/p-oshibka-light.webp" width="100%" alt="">
</picture>
</p>

| Что на экране | Что делать |
|---|---|
| «Собрано не всё» | Прочитанное сохранено, причина названа рядом. Повторите команду |
| «WB закрыл этот адрес» | Обновите парсер: `uvx wildberries-parser@latest --version` |
| «Чтобы их получить, нужен ключ MPData» | Сохраните ключ, как в шаге 2, и откройте новое окно |
| «Ключ не подошёл» | Скопируйте ключ целиком или создайте новый |
| «Не хватило кредитов» | Уменьшите `--limit` или подождите: дата обновления видна в кабинете на странице [«Оплата»](https://app.mpdata.dev/billing). Карточка и отзывы работают и без кредитов |
| «Слишком много запросов» | Подождите, сколько написано, и повторите. За отказ кредиты не списываются |
| «Файл открыт в Excel» | Закройте его и повторите |
| `uvx` не найден | Откройте новое окно терминала после установки `uv` |

Похоже на ошибку в самом парсере? Напишите нам [на GitHub](https://github.com/mpdata-dev/wildberries-parser/issues) или на [support@mpdata.dev](mailto:support@mpdata.dev). Ключ не присылайте.

<a href="https://github.com/mpdata-dev/ozon-wb-shop-scout"><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/dalshe-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/dalshe-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/dalshe-dark.webp">
  <img src="docs/dalshe-light.webp" width="100%" alt="Если конкурентов много: Разведчик магазинов сам проверяет их магазины на Ozon и Wildberries.">
</picture></a>

Для Ozon есть [такой же парсер](https://github.com/mpdata-dev/ozon-parser).

Лицензия [MIT](LICENSE), авторы использованного кода указаны в [THIRD_PARTY.md](THIRD_PARTY.md).

*Wildberries (WB) scraper: a seller's whole shop to Excel with one command; product cards and reviews need no API key.*
