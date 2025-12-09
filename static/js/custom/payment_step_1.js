document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('billingForm');
    const formError = document.getElementById('formError');
    let validationActivated = false; // Flag to check if submit has been attempted once

    // Helper function to validate a single field
    function validateField(input) {
        const feedback = input.nextElementSibling;
        let isValid = true;

        // Check for empty required fields
        if (input.required && input.value.trim() === '') {
            isValid = false;
        }

        // Check for specific formats like email
        if (input.type === 'email' && input.value.trim() !== '') {
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (!emailRegex.test(input.value.trim())) {
                isValid = false;
            }
        }
        
        // Show/hide error messages only if validation has been activated by a submit attempt
        if (validationActivated) {
            if (!isValid) {
                input.classList.add('is-invalid');
                input.classList.remove('is-valid');
                if (feedback) feedback.style.display = 'block';
            } else {
                input.classList.remove('is-invalid');
                input.classList.add('is-valid');
                if (feedback) feedback.style.display = 'none';
            }
        }

        return isValid;
    }

    // Main function to validate the entire form
    function validateForm() {
        let isFormValid = true;
        form.querySelectorAll('input[required]').forEach(input => {
            if (!validateField(input)) {
                isFormValid = false;
            }
        });
        return isFormValid;
    }
    
    // Function to add real-time validation listeners after the first submit attempt
    function addRealTimeValidation() {
        form.querySelectorAll('input[required]').forEach(input => {
            input.addEventListener('input', () => validateField(input));
        });
    }

    // Form submission event listener
    form.addEventListener('submit', function(e) {
        // Activate validation on the first submit attempt
        validationActivated = true; 

        if (!validateForm()) {
            e.preventDefault(); // Stop form submission if invalid
            formError.style.display = 'block'; // Show general error message
            
            // Add real-time validation for a better user experience after the first error
            addRealTimeValidation();
        } else {
            formError.style.display = 'none'; // Hide error if form is valid
        }
    });

    // Clean up form on page load (remove any browser-cached invalid states)
    form.querySelectorAll('input').forEach(input => {
        input.classList.remove('is-invalid', 'is-valid');
    });
});