from create_bot import bot
from data_base import sqlite_db
from keyboards import button_case_admin
from aiogram import types, Dispatcher
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters import Text
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

ID = None


def is_admin(message: types.Message) -> bool:
    """Функция, которая пропускает сообщения от модератора"""
    return message.from_user.id == ID


class FSMAdmin(StatesGroup):
    photo = State()
    name = State()
    description = State()
    price = State()


async def save_and_ask_next(message: types.Message, state: FSMContext, key: str, value, reply_text: str):
    async with state.proxy() as data:
        data[key] = value
        await FSMAdmin.next()
        await message.reply(reply_text)


# Получаем ID текущего модератора
async def make_changes_command(message: types.Message):
    global ID
    ID = message.from_user.id
    await bot.send_message(message.from_user.id, 'Что надо хозяин?', reply_markup=button_case_admin)
    await message.delete()


# Начало диалога загрузки нового пункта меню
async def cm_start(message: types.Message):
    if not is_admin(message):
        return
    await FSMAdmin.photo.set()
    await message.reply('Загрузи фото')


# Выход из состояний
async def cancel_handler(message: types.Message, state: FSMContext):
    if not is_admin(message):
        return
    current_state = await state.get_state()
    if current_state is None:
        return
    await state.finish()
    await message.reply('Ок')


# Ловим первый ответ и пишем в словарь
async def load_photo(message: types.Message, state: FSMContext):
    if not is_admin(message):
        return
    async with state.proxy() as data:
        data['photo'] = message.photo[0].file_id
    await FSMAdmin.next()
    await message.reply('Теперь введи название')


# Ловим второй ответ
async def load_name(message: types.Message, state: FSMContext):
    if not is_admin(message):
        return
    await save_and_ask_next(message, state, 'name', message.text, 'Введи описание')


# Ловим третий ответ
async def load_description(message: types.Message, state: FSMContext):
    if not is_admin(message):
        return
    await save_and_ask_next(message, state, 'description', message.text, 'Теперь укажи цену')


# Ловим последний ответ и используем полученные данные
async def load_price(message: types.Message, state: FSMContext):
    if not is_admin(message):
        return
    async with state.proxy() as data:
        data['price'] = float(message.text)
    await sqlite_db.sql_add_command(state)
    await state.finish()


async def del_callback_run(callback_query: types.CallbackQuery):
    await sqlite_db.sql_delete_command(callback_query.data.replace('del ', ''))
    await callback_query.answer(text=f'{callback_query.data.replace("del ", "")} удалена.', show_alert=True)


async def delete_item(message: types.Message):
    if not is_admin(message):
        return
    read = await sqlite_db.sql_read2()
    for ret in read:
        await bot.send_photo(message.from_user.id, ret[0], f'{ret[1]}\nОписание: {ret[2]}\nЦена: {ret[-1]}')
        await bot.send_message(message.from_user.id, text='^^^', reply_markup=InlineKeyboardMarkup() \
                               .add(InlineKeyboardButton(f'Удалить {ret[1]}', callback_data=f'del {ret[1]}')))


# Регистрируем хендлеры
def register_handlers_admin(dp: Dispatcher):
    dp.register_message_handler(cm_start, commands=['Загрузить'], state=None)
    dp.register_message_handler(cancel_handler, state='*', commands='отмена')
    dp.register_message_handler(cancel_handler, Text(equals='отмена', ignore_case=True), state='*')
    dp.register_message_handler(load_photo, content_types=['photo'], state=FSMAdmin.photo)
    dp.register_message_handler(load_name, state=FSMAdmin.name)
    dp.register_message_handler(load_description, state=FSMAdmin.description)
    dp.register_message_handler(load_price, state=FSMAdmin.price)
    dp.register_message_handler(make_changes_command, commands=['moderator'], is_chat_admin=True)

    dp.register_message_handler(delete_item, commands=['Удалить'])
    dp.register_callback_query_handler(del_callback_run, lambda x: x.data and x.data.startswith('del '))
