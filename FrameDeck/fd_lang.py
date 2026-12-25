"""Panel language. English is written in the code, Russian is looked up here."""

RUSSIAN = {
    # Tooltips
    'Collapse or expand child objects': 'Свернуть или развернуть дочерние объекты',
    'Video · visible in viewport and render': 'Video · видимость во вьюпорте и рендере',
    'Lock · protect from edits in FrameDeck': 'Lock · блокировка в FrameDeck',
    'Shy · hide from the list': 'Shy · скрыть из списка',
    'Turn the generator or deformer on or off': 'Включить или выключить генератор или деформатор',
    'Snap to keys and edges': 'Привязка к ключам и границам',
    'Play   Space': 'Воспроизведение   Space',
    'Search   Ctrl+F': 'Поиск   Ctrl+F',
    'Current time · drag, or click to type   Alt+Shift+J · Ctrl+click switches the format':
        'Текущее время · потяни или щёлкни для ввода   Alt+Shift+J · Ctrl+щелчок меняет формат',
    'Add marker': 'Добавить маркер',
    'Hide shy layers': 'Скрыть слои Shy',
    'Show the whole range': 'Весь диапазон',
    'Panel menu': 'Меню панели',
    'Zoom in   =': 'Приблизить   =',
    'Zoom out   −': 'Отдалить   −',
    'Switch between value graph and speed graph': 'Переключить график значений и график скорости',
    'Drag to resize the columns': 'Потяни для изменения ширины колонок',
    'Current time': 'Текущее время',
    'Key · drag to move in time': 'Ключ · потяни по времени',
    'Move the layer with its keys': 'Сдвиг слоя вместе с ключами',
    'Drag to change · Ctrl slower · Shift faster · Click to type':
        'Потяни для изменения · Ctrl медленнее · Shift быстрее · Щелчок для ввода',
    'Turn animation on or off': 'Включить или отключить анимацию',
    'Add or remove a key': 'Добавить или убрать ключ',
    'Show properties': 'Развернуть свойства',
    'Keyboard shortcuts': 'Сочетания клавиш',
    'Link or unlink the Scale axes': 'Связать или разделить оси Scale',
    'Work area start · B': 'Начало рабочей области · B',
    'Work area end · N': 'Конец рабочей области · N',
    'Scroll the ruler': 'Прокрутить шкалу',
    'Start of the visible range': 'Начало видимого диапазона',
    'End of the visible range': 'Конец видимого диапазона',
    'Time zoom': 'Масштаб времени',
    'Visibility edge · drag to move in time': 'Граница видимости · потяни по времени',
    'not assigned': 'не назначен',
    'Viewport': 'Вьюпорт',
    'Render': 'Рендер',
    'on': 'вкл.',
    'off': 'выкл.',
    # Panel text and notes
    'No matches': 'Нет совпадений',
    'The scene has no objects yet': 'В сцене пока нет объектов',
    'Select a property with keys': 'Выбери свойство с ключами',
    'Select keys first': 'Сначала выдели ключи',
    'Frozen Position has no keys': 'У Frozen Position нет ключей',
    'Marker': 'Маркер',
    'Copy': 'Копия',
    'Above': 'Выше',
    'Below': 'Ниже',
    'Into': 'Вложить в',
    'To the end of the list': 'В конец списка',
    # Questions
    'Delete the selected objects and their children from the scene?':
        'Удалить из сцены выбранные объекты вместе с дочерними?',
    'Turn off the stopwatch and remove all keys of “{}”?': 'Отключить секундомер и убрать все ключи «{}»?',
    # Problems
    'Enter a valid number.': 'Введите корректное число.',
    'The number must be finite.': 'Число должно быть конечным.',
    'Enter a frame, a timecode or an offset such as +10.': 'Введите кадр, таймкод или сдвиг, например +10.',
    'There is already a key at this frame.': 'На этом кадре уже есть ключ.',
    'This object has no numeric properties to animate.': 'У объекта нет доступных числовых свойств.',
    'The object is not in an open scene.': 'Объект не находится в открытой сцене.',
    'The layer is locked.': 'Слой заблокирован.',
    'This parameter does not support numeric animation.': 'Этот параметр не поддерживает числовую анимацию.',
    'The object has several visibility tracks of the same kind.':
        'У объекта несколько дорожек одного типа видимости.',
    'Turn on the visibility track in Cinema 4D first.': 'Сначала включи дорожку видимости в Cinema.',
    'Edit looped visibility in the Cinema 4D Timeline.':
        'Редактирование зацикленной видимости доступно в Timeline Cinema.',
    'The layer cannot start after it ends.': 'Начало слоя не может быть позже его конца.',
    'The edge cannot cross another visibility key.': 'Граница не может пересекать другой ключ видимости.',
    # Help window
    'properties, Shift adds': 'свойства, Shift добавляет',
    'with keys / changed': 'с ключами / изменённые',
    'key': 'ключ',
    'move the layer, Alt trims': 'сдвиг слоя, Alt обрезает',
    'layer start and end': 'начало и конец слоя',
    'previous / next key or marker': 'предыдущий / следующий ключ или маркер',
    'work area': 'рабочая область',
    'split the layer': 'разделить слой',
    'Ctrl + click on the time': 'Ctrl + щелчок по времени',
    'frames or timecode': 'кадры или таймкод',
    'Alt + wheel': 'Alt + колесо',
    'zoom': 'масштаб',
    'Shift + wheel': 'Shift + колесо',
    'scroll': 'прокрутка',
    'Right click': 'Правая кнопка',
    'layer or key menu': 'меню слоя или ключа',
}

russian = False


def tr(text):
    """Return the text in the language chosen in the panel menu."""
    return RUSSIAN.get(text, text) if russian else text
