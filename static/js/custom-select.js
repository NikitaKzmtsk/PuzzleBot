/**
 * Кастомный Select - Рабочая версия
 * v3.0
 */

class CustomSelect {
    constructor(selectElement) {
        this.selectElement = selectElement;
        this.options = Array.from(selectElement.options);
        this.selectedIndex = selectElement.selectedIndex;
        this.isOpen = false;
        this.isInitializing = true;
        
        this.createCustomSelect();
        this.attachEventListeners();
        
        // Даём время на инициализацию
        setTimeout(() => {
            this.isInitializing = false;
        }, 200);
    }
    
    createCustomSelect() {
        // Создаем wrapper
        this.wrapper = document.createElement('div');
        this.wrapper.className = 'custom-select-wrapper';
        
        if (this.selectElement.classList.contains('form-select-sm')) {
            this.wrapper.classList.add('custom-select-sm');
        }
        if (this.selectElement.classList.contains('form-select-lg')) {
            this.wrapper.classList.add('custom-select-lg');
        }
        if (this.selectElement.disabled) {
            this.wrapper.classList.add('custom-select-disabled');
        }
        
        // Создаем trigger
        this.trigger = document.createElement('div');
        this.trigger.className = 'custom-select-trigger';
        this.trigger.innerHTML = `
            <span class="custom-select-value">${this.options[this.selectedIndex]?.text || 'Выберите...'}</span>
            <span class="custom-select-arrow">
                <svg width="12" height="8" viewBox="0 0 12 8" fill="none">
                    <path d="M1 1L6 6L11 1" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>
            </span>
        `;
        
        // Создаем dropdown
        this.dropdown = document.createElement('div');
        this.dropdown.className = 'custom-select-dropdown';
        
        // Создаем опции
        this.optionsList = document.createElement('div');
        this.optionsList.className = 'custom-select-options';
        
        this.options.forEach((option, index) => {
            if (option.value === '' && option.text === '') return;
            
            const optionElement = document.createElement('div');
            optionElement.className = 'custom-select-option';
            optionElement.textContent = option.text;
            optionElement.dataset.value = option.value;
            optionElement.dataset.index = index;
            
            if (index === this.selectedIndex) {
                optionElement.classList.add('selected');
            }
            
            if (option.disabled) {
                optionElement.classList.add('disabled');
            }
            
            this.optionsList.appendChild(optionElement);
        });
        
        this.dropdown.appendChild(this.optionsList);
        
        // Собираем все вместе
        this.wrapper.appendChild(this.trigger);
        this.wrapper.appendChild(this.dropdown);
        
        // Заменяем оригинальный select
        this.selectElement.setAttribute('data-custom-select', 'true');
        this.selectElement.parentNode.insertBefore(this.wrapper, this.selectElement);
    }
    
    attachEventListeners() {
        // Клик по trigger - используем mousedown вместо click
        this.trigger.addEventListener('mousedown', (e) => {
            e.preventDefault();
            e.stopPropagation();
            if (!this.selectElement.disabled && !this.isInitializing) {
                this.toggle();
            }
        });
        
        // Клик по опции
        this.optionsList.addEventListener('mousedown', (e) => {
            e.preventDefault();
            e.stopPropagation();
            const option = e.target.closest('.custom-select-option');
            if (option && !option.classList.contains('disabled')) {
                this.selectOption(option);
            }
        });
        
        // Закрытие при клике вне - используем mousedown
        this.outsideClickHandler = (e) => {
            if (this.isInitializing) return;
            
            if (!this.wrapper.contains(e.target) && this.isOpen) {
                this.close();
            }
        };
        
        // Добавляем обработчик с задержкой
        setTimeout(() => {
            document.addEventListener('mousedown', this.outsideClickHandler);
        }, 250);
    }
    
    toggle() {
        if (this.isOpen) {
            this.close();
        } else {
            this.open();
        }
    }
    
    open() {
        if (this.isOpen || this.isInitializing) return;
        
        // Закрываем все другие селекты
        document.querySelectorAll('.custom-select-wrapper.open').forEach(wrapper => {
            if (wrapper !== this.wrapper) {
                wrapper.classList.remove('open');
            }
        });
        
        this.isOpen = true;
        this.wrapper.classList.add('open');
        
        // Проверяем, нужно ли открывать вверх
        this.checkPosition();
        
        // Скроллим к выбранной опции
        const selected = this.optionsList.querySelector('.custom-select-option.selected');
        if (selected) {
            setTimeout(() => {
                selected.scrollIntoView({ block: 'nearest' });
            }, 50);
        }
    }
    
    close() {
        if (!this.isOpen) return;
        
        this.isOpen = false;
        this.wrapper.classList.remove('open');
    }
    
    checkPosition() {
        const rect = this.wrapper.getBoundingClientRect();
        const spaceBelow = window.innerHeight - rect.bottom;
        const spaceAbove = rect.top;
        const dropdownHeight = 300;
        
        if (spaceBelow < dropdownHeight && spaceAbove > spaceBelow) {
            this.wrapper.classList.add('open-upward');
        } else {
            this.wrapper.classList.remove('open-upward');
        }
    }
    
    selectOption(optionElement) {
        const index = parseInt(optionElement.dataset.index);
        
        // Обновляем UI
        this.optionsList.querySelectorAll('.custom-select-option').forEach(opt => {
            opt.classList.remove('selected');
        });
        optionElement.classList.add('selected');
        
        // Обновляем trigger
        this.trigger.querySelector('.custom-select-value').textContent = optionElement.textContent;
        
        // Обновляем оригинальный select
        this.selectElement.selectedIndex = index;
        
        // Триггерим событие change
        const event = new Event('change', { bubbles: true });
        this.selectElement.dispatchEvent(event);
        
        // Закрываем dropdown
        this.close();
    }
    
    destroy() {
        // Удаляем обработчики
        if (this.outsideClickHandler) {
            document.removeEventListener('mousedown', this.outsideClickHandler);
        }
        
        this.wrapper.remove();
        this.selectElement.removeAttribute('data-custom-select');
    }
}

// Автоматическая инициализация
document.addEventListener('DOMContentLoaded', function() {
    const selects = document.querySelectorAll('select.form-select, select.form-control');
    const customSelects = [];
    
    selects.forEach(select => {
        // Пропускаем мультиселекты
        if (select.multiple) return;
        
        // Пропускаем, если уже инициализирован
        if (select.dataset.customSelect) return;
        
        try {
            const customSelect = new CustomSelect(select);
            customSelects.push(customSelect);
        } catch (e) {
            console.error('Failed to initialize custom select:', e);
        }
    });
    
    console.log(`✨ Initialized ${customSelects.length} custom selects`);
    
    // Сохраняем в window для доступа
    window.customSelects = customSelects;
});

// Экспорт класса
window.CustomSelect = CustomSelect;
