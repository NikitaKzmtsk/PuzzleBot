/**
 * Улучшенный File Input
 * Добавляет отображение выбранного файла и drag & drop
 */

document.addEventListener('DOMContentLoaded', function() {
    // Группируем file inputs в строку (для десктопа)
    groupFileInputsInRow();
    
    // Находим все file inputs
    const fileInputs = document.querySelectorAll('input[type="file"]');
    
    fileInputs.forEach(input => {
        // Создаем текст для отображения выбранного файла
        const label = document.querySelector(`label[for="${input.id}"]`);
        
        if (label) {
            // Создаем элемент для отображения имени файла
            let fileText = label.nextElementSibling;
            if (!fileText || !fileText.classList.contains('file-input-text')) {
                fileText = document.createElement('span');
                fileText.className = 'file-input-text';
                fileText.textContent = 'Файл не выбран';
                label.parentNode.insertBefore(fileText, label.nextSibling);
            }
            
            // Обработчик изменения файла
            input.addEventListener('change', function() {
                if (this.files && this.files.length > 0) {
                    const file = this.files[0];
                    const fileName = file.name;
                    const fileSize = formatFileSize(file.size);
                    
                    fileText.textContent = `✓ ${fileName} (${fileSize})`;
                    fileText.classList.add('has-file');
                    
                    // Анимация
                    label.style.animation = 'filePulse 0.3s ease';
                    setTimeout(() => {
                        label.style.animation = '';
                    }, 300);
                } else {
                    fileText.textContent = 'Файл не выбран';
                    fileText.classList.remove('has-file');
                }
            });
            
            // Drag & Drop
            label.addEventListener('dragover', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.style.borderColor = 'var(--primary-light)';
                this.style.background = 'linear-gradient(135deg, rgba(139, 92, 246, 0.4), rgba(124, 58, 237, 0.4))';
            });
            
            label.addEventListener('dragleave', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.style.borderColor = '';
                this.style.background = '';
            });
            
            label.addEventListener('drop', function(e) {
                e.preventDefault();
                e.stopPropagation();
                this.style.borderColor = '';
                this.style.background = '';
                
                const files = e.dataTransfer.files;
                if (files.length > 0) {
                    input.files = files;
                    
                    // Триггерим событие change
                    const event = new Event('change', { bubbles: true });
                    input.dispatchEvent(event);
                }
            });
        }
    });
    
    // Добавляем стили для анимации
    const style = document.createElement('style');
    style.textContent = `
        @keyframes filePulse {
            0% {
                transform: scale(1);
                box-shadow: 0 0 0 0 rgba(139, 92, 246, 0.7);
            }
            50% {
                transform: scale(1.05);
                box-shadow: 0 0 0 10px rgba(139, 92, 246, 0);
            }
            100% {
                transform: scale(1);
                box-shadow: 0 0 0 0 rgba(139, 92, 246, 0);
            }
        }
        
        .file-input-text {
            transition: all 0.3s ease;
        }
        
        .file-input-text.has-file {
            animation: fadeIn 0.3s ease;
        }
        
        @keyframes fadeIn {
            from {
                opacity: 0;
                transform: translateY(-5px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }
        
        /* Горизонтальное расположение file inputs на десктопе */
        .file-inputs-row {
            display: grid;
            gap: 1rem;
            margin-bottom: 1rem;
        }
        
        /* Десктоп: 3 колонки */
        @media (min-width: 992px) {
            .file-inputs-row {
                grid-template-columns: repeat(3, 1fr);
            }
        }
        
        /* Планшет: 2 колонки */
        @media (min-width: 768px) and (max-width: 991px) {
            .file-inputs-row {
                grid-template-columns: repeat(2, 1fr);
            }
        }
        
        /* Мобильный: 1 колонка */
        @media (max-width: 767px) {
            .file-inputs-row {
                grid-template-columns: 1fr;
            }
        }
        
        /* Убираем нижний отступ у дочерних элементов */
        .file-inputs-row > div {
            min-width: 0;
            margin-bottom: 0 !important;
        }
    `;
    document.head.appendChild(style);
    
    console.log(`✨ Initialized ${fileInputs.length} file inputs`);
});

/**
 * Группирует file inputs в один контейнер для горизонтального расположения
 */
function groupFileInputsInRow() {
    // Находим все file inputs в форме
    const forms = document.querySelectorAll('form');
    
    forms.forEach(form => {
        const fileInputs = form.querySelectorAll('input[type="file"]');
        
        if (fileInputs.length > 1) {
            // Находим родительские контейнеры
            // Crispy forms использует div с классами типа mb-3, form-group и т.д.
            const containers = [];
            fileInputs.forEach(input => {
                // Ищем ближайший контейнер поля (может быть .mb-3, .form-group, div[id*="div_id"])
                let container = input.closest('.mb-3, .form-group, div[id*="div_id"], div[class*="mb-"]');
                
                // Если не нашли, пробуем найти родителя с label
                if (!container) {
                    const label = document.querySelector(`label[for="${input.id}"]`);
                    if (label) {
                        container = label.parentElement;
                    }
                }
                
                if (container && !containers.includes(container)) {
                    containers.push(container);
                }
            });
            
            if (containers.length > 1) {
                // Проверяем, не сгруппированы ли уже
                if (containers[0].parentElement.classList.contains('file-inputs-row')) {
                    console.log('✓ File inputs already grouped');
                    return;
                }
                
                // Создаем wrapper для горизонтального расположения
                const wrapper = document.createElement('div');
                wrapper.className = 'file-inputs-row';
                
                // Вставляем wrapper перед первым контейнером
                containers[0].parentNode.insertBefore(wrapper, containers[0]);
                
                // Перемещаем все контейнеры в wrapper
                containers.forEach(container => {
                    wrapper.appendChild(container);
                });
                
                console.log(`✨ Grouped ${containers.length} file inputs in a row`);
            }
        }
    });
}

/**
 * Форматирование размера файла
 */
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

/**
 * Создание drag & drop зоны
 */
function createDropZone(inputId, options = {}) {
    const input = document.getElementById(inputId);
    if (!input) return;
    
    const dropZone = document.createElement('div');
    dropZone.className = 'file-drop-zone';
    dropZone.innerHTML = `
        <div class="file-drop-zone-icon">${options.icon || '📁'}</div>
        <div class="file-drop-zone-text">${options.text || 'Перетащите файл сюда'}</div>
        <div class="file-drop-zone-hint">${options.hint || 'или нажмите для выбора'}</div>
    `;
    
    // Заменяем input на drop zone
    input.style.display = 'none';
    input.parentNode.insertBefore(dropZone, input);
    
    // Обработчики
    dropZone.addEventListener('click', () => input.click());
    
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });
    
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            input.files = files;
            
            // Обновляем текст
            const file = files[0];
            dropZone.querySelector('.file-drop-zone-text').textContent = `✓ ${file.name}`;
            dropZone.querySelector('.file-drop-zone-hint').textContent = formatFileSize(file.size);
            
            // Триггерим событие
            const event = new Event('change', { bubbles: true });
            input.dispatchEvent(event);
        }
    });
    
    // Обработчик изменения через input
    input.addEventListener('change', function() {
        if (this.files && this.files.length > 0) {
            const file = this.files[0];
            dropZone.querySelector('.file-drop-zone-text').textContent = `✓ ${file.name}`;
            dropZone.querySelector('.file-drop-zone-hint').textContent = formatFileSize(file.size);
        }
    });
}

// Экспорт функций
window.createDropZone = createDropZone;
window.formatFileSize = formatFileSize;
window.groupFileInputsInRow = groupFileInputsInRow;
