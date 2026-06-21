/**
 * Улучшенная анимация для выпадающих списков (select)
 * Добавляет плавные переходы и визуальные эффекты
 */

document.addEventListener('DOMContentLoaded', function() {
    // Находим все select элементы
    const selects = document.querySelectorAll('.form-select, select.form-control');
    
    selects.forEach(select => {
        // Добавляем wrapper для кастомной стрелки (если нужно)
        if (!select.parentElement.classList.contains('custom-select-wrapper')) {
            // Уже стилизовано через CSS
        }
        
        // Анимация при изменении значения
        select.addEventListener('change', function() {
            // Добавляем класс для анимации
            this.classList.add('select-changed');
            
            // Убираем класс через 300ms
            setTimeout(() => {
                this.classList.remove('select-changed');
            }, 300);
            
            // Эффект "пульсации"
            this.style.transform = 'scale(1.02)';
            setTimeout(() => {
                this.style.transform = 'scale(1)';
            }, 150);
        });
        
        // Анимация при фокусе
        select.addEventListener('focus', function() {
            this.classList.add('select-focused');
        });
        
        select.addEventListener('blur', function() {
            this.classList.remove('select-focused');
        });
        
        // Анимация при наведении
        select.addEventListener('mouseenter', function() {
            if (!this.disabled) {
                this.style.transition = 'all 0.3s ease';
            }
        });
    });
    
    // Добавляем стили для анимации изменения
    const style = document.createElement('style');
    style.textContent = `
        .select-changed {
            animation: selectPulse 0.3s ease;
        }
        
        @keyframes selectPulse {
            0% {
                box-shadow: 0 0 0 0 rgba(139, 92, 246, 0.7);
            }
            50% {
                box-shadow: 0 0 0 8px rgba(139, 92, 246, 0);
            }
            100% {
                box-shadow: 0 0 0 0 rgba(139, 92, 246, 0);
            }
        }
        
        .select-focused {
            animation: selectFocusGlow 0.3s ease forwards;
        }
        
        @keyframes selectFocusGlow {
            from {
                box-shadow: 0 0 0 0 rgba(139, 92, 246, 0);
            }
            to {
                box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.3), 0 4px 16px rgba(139, 92, 246, 0.4);
            }
        }
        
        /* Анимация для option при hover (работает в некоторых браузерах) */
        .form-select option:hover {
            animation: optionHighlight 0.2s ease;
        }
        
        @keyframes optionHighlight {
            0% {
                background-color: rgba(139, 92, 246, 0);
            }
            100% {
                background-color: rgba(139, 92, 246, 0.3);
            }
        }
    `;
    document.head.appendChild(style);
    
    // Улучшенная анимация для мультиселектов
    const multiSelects = document.querySelectorAll('select[multiple]');
    multiSelects.forEach(select => {
        select.addEventListener('change', function() {
            const selectedOptions = Array.from(this.selectedOptions);
            
            // Анимация для выбранных опций
            selectedOptions.forEach((option, index) => {
                setTimeout(() => {
                    option.style.animation = 'optionSelect 0.3s ease';
                }, index * 50);
            });
        });
    });
    
    // Добавляем стили для мультиселекта
    const multiStyle = document.createElement('style');
    multiStyle.textContent = `
        @keyframes optionSelect {
            0% {
                transform: translateX(-5px);
                opacity: 0.5;
            }
            100% {
                transform: translateX(0);
                opacity: 1;
            }
        }
        
        select[multiple] {
            min-height: 150px;
            padding: 0.5rem;
        }
        
        select[multiple] option {
            padding: 0.5rem 1rem;
            margin: 0.25rem 0;
            border-radius: 8px;
            transition: all 0.2s ease;
        }
        
        select[multiple] option:hover {
            background: rgba(139, 92, 246, 0.2) !important;
            transform: translateX(5px);
        }
        
        select[multiple] option:checked {
            background: linear-gradient(135deg, #8b5cf6, #7c3aed) !important;
            color: white !important;
            font-weight: 600;
        }
    `;
    document.head.appendChild(multiStyle);
    
    console.log('✨ Select animations initialized');
});

/**
 * Функция для программного открытия select с анимацией
 */
function openSelectWithAnimation(selectElement) {
    if (selectElement && selectElement.tagName === 'SELECT') {
        selectElement.focus();
        selectElement.click();
        
        // Добавляем класс для анимации
        selectElement.classList.add('select-opening');
        setTimeout(() => {
            selectElement.classList.remove('select-opening');
        }, 300);
    }
}

// Экспортируем функцию для использования в других скриптах
window.openSelectWithAnimation = openSelectWithAnimation;
