document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('creditCardForm');
    const formError = document.getElementById('formError');
    let validationActivated = false;

    // Add is-invalid class style for visual feedback
    const style = document.createElement('style');
    style.innerHTML = `
        .is-invalid {
            border-color: #dc3545 !important;
        }
        .is-valid {
            border-color: #28a745 !important;
        }
    `;
    document.head.appendChild(style);

    function validateField(input) {
        let isValid = true;

        if (input.required && input.value.trim() === '') {
            isValid = false;
        } else {
            switch (input.id) {
                case 'card_number':
                    if (!/^\d{16}$/.test(input.value.replace(/\s/g, ''))) {
                        isValid = false;
                    }
                    break;
                case 'expiry_month':
                    const month = parseInt(input.value, 10);
                    if (isNaN(month) || month < 1 || month > 12) {
                        isValid = false;
                    }
                    break;
                case 'expiry_year':
                    const year = parseInt(input.value, 10);
                    const currentYear = new Date().getFullYear() % 100;
                    if (isNaN(year) || year < currentYear || year > currentYear + 10) {
                        isValid = false;
                    }
                    break;
                case 'cvv':
                    if (!/^\d{3,4}$/.test(input.value)) {
                        isValid = false;
                    }
                    break;
            }
        }

        if (validationActivated) {
            if (!isValid) {
                input.classList.add('is-invalid');
                input.classList.remove('is-valid');
            } else {
                input.classList.remove('is-invalid');
                input.classList.add('is-valid');
            }
        }

        return isValid;
    }

    function validateForm() {
        let isFormValid = true;
        form.querySelectorAll('input[required]').forEach(input => {
            if (!validateField(input)) {
                isFormValid = false;
            }
        });
        return isFormValid;
    }

    function addRealTimeValidation() {
        form.querySelectorAll('input[required]').forEach(input => {
            input.addEventListener('input', () => validateField(input));
        });
    }

    if (form) {
        form.addEventListener('submit', function(e) {
            validationActivated = true;

            if (!validateForm()) {
                e.preventDefault();
                if (formError) {
                    formError.style.display = 'block';
                    formError.textContent = 'Please correct the errors before proceeding.';
                }
                addRealTimeValidation();
            } else {
                if (formError) formError.style.display = 'none';
            }
        });

        form.querySelectorAll('input').forEach(input => {
            input.classList.remove('is-invalid', 'is-valid');
        });
    }
});