// Validation Functions
function validatePlanName() {
    const nameInput = document.getElementById('subscription_plan_name');
    const nameError = document.getElementById('nameError');
    const name = nameInput.value.trim();
    
    if (name.length < 3 || name.length > 100) {
        nameInput.classList.add('is-invalid');
        nameError.textContent = 'Plan name must be between 3 and 100 characters';
        return false;
    } else {
        nameInput.classList.remove('is-invalid');
        nameInput.classList.add('is-valid');
        return true;
    }
}

function validatePlanType() {
    const typeInput = document.getElementById('subscription_plan_type');
    const typeError = document.getElementById('typeError');
    
    if (!typeInput.value) {
        typeInput.classList.add('is-invalid');
        return false;
    } else {
        typeInput.classList.remove('is-invalid');
        typeInput.classList.add('is-valid');
        return true;
    }
}

function validatePrice() {
    const priceInput = document.getElementById('subscription_plan_price');
    const priceError = document.getElementById('priceError');
    const price = parseFloat(priceInput.value);
    
    if (!priceInput.value || price < 0.01 || price > 999999.99) {
        priceInput.classList.add('is-invalid');
        priceError.textContent = 'Price must be between $0.01 and $999,999.99';
        return false;
    } else {
        priceInput.classList.remove('is-invalid');
        priceInput.classList.add('is-valid');
        return true;
    }
}

function validateDescription() {
    const descInput = document.getElementById('subscription_plan_description');
    const countElement = document.getElementById('descriptionCount');
    
    countElement.textContent = descInput.value.length;
    
    if (descInput.value.length <= 500) {
        descInput.classList.remove('is-invalid');
        if (descInput.value.length > 0) {
            descInput.classList.add('is-valid');
        }
        return true;
    } else {
        descInput.classList.add('is-invalid');
        return false;
    }
}

function validateCredits() {
    const creditsInput = document.getElementById('subscription_plan_credits');
    const creditsError = document.getElementById('creditsError');
    const credits = parseInt(creditsInput.value);
    
    // Only validate if credit fields are visible and has value
    if (document.getElementById('creditFields').style.display !== 'none') {
        if (!creditsInput.value || credits < 1 || credits > 999999) {
            creditsInput.classList.add('is-invalid');
            creditsError.textContent = 'Credits must be between 1 and 999,999';
            return false;
        } else {
            creditsInput.classList.remove('is-invalid');
            creditsInput.classList.add('is-valid');
            return true;
        }
    }
    return true; // If not visible, consider valid
}

function validateGmbSearches() {
    const gmbInput = document.getElementById('subscription_plan_gmb_searches');
    const gmbError = document.getElementById('gmbError');
    const gmb = parseInt(gmbInput.value);
    
    // Only validate if fixed fields are visible
    if (document.getElementById('fixedFields').style.display !== 'none') {
        if (gmbInput.value === '' || gmb < 0 || gmb > 999999) {
            gmbInput.classList.add('is-invalid');
            gmbError.textContent = 'GMB searches must be between 0 and 999,999';
            return false;
        } else {
            gmbInput.classList.remove('is-invalid');
            gmbInput.classList.add('is-valid');
            return true;
        }
    }
    return true; // If not visible, consider valid
}

function validateCompanySearches() {
    const companyInput = document.getElementById('subscription_plan_company_searches');
    const companyError = document.getElementById('companyError');
    const company = parseInt(companyInput.value);
    
    // Only validate if fixed fields are visible
    if (document.getElementById('fixedFields').style.display !== 'none') {
        if (companyInput.value === '' || company < 0 || company > 999999) {
            companyInput.classList.add('is-invalid');
            companyError.textContent = 'Company searches must be between 0 and 999,999';
            return false;
        } else {
            companyInput.classList.remove('is-invalid');
            companyInput.classList.add('is-valid');
            return true;
        }
    }
    return true; // If not visible, consider valid
}

function validateGoogleSearches() {
    const googleInput = document.getElementById('subscription_plan_google_searches');
    const googleError = document.getElementById('googleError');
    const google = parseInt(googleInput.value);
    
    // Only validate if fixed fields are visible
    if (document.getElementById('fixedFields').style.display !== 'none') {
        if (googleInput.value === '' || google < 0 || google > 999999) {
            googleInput.classList.add('is-invalid');
            googleError.textContent = 'Google searches must be between 0 and 999,999';
            return false;
        } else {
            googleInput.classList.remove('is-invalid');
            googleInput.classList.add('is-valid');
            return true;
        }
    }
    return true; // If not visible, consider valid
}

function validateModuleAccess() {
    const gmbCheck = document.getElementById('subscription_plan_has_gmb_access');
    const companyCheck = document.getElementById('subscription_plan_has_company_access');
    const googleCheck = document.getElementById('subscription_plan_has_google_search_access');
    const moduleError = document.getElementById('moduleError');
    
    const hasAccess = gmbCheck.checked || companyCheck.checked || googleCheck.checked;
    
    if (!hasAccess) {
        moduleError.classList.remove('d-none');
        return false;
    } else {
        moduleError.classList.add('d-none');
        return true;
    }
}

// Main Form Validation
function validateForm() {
    const validations = [
        validatePlanName(),
        validatePlanType(),
        validatePrice(),
        validateDescription(),
        validateModuleAccess()
    ];
    
    // Plan type specific validations (only validate if fields are visible)
    const planType = document.getElementById('subscription_plan_type').value;
    if (planType === 'CREDIT') {
        validations.push(validateCredits());
    } else if (planType === 'FIXED') {
        validations.push(validateGmbSearches());
        validations.push(validateCompanySearches());
        validations.push(validateGoogleSearches());
    }
    
    const isValid = validations.every(validation => validation === true);
    const submitBtn = document.getElementById('submitPlanBtn');
    
    submitBtn.disabled = !isValid;
    return isValid;
}

// Real-time validation with debouncing
let validationTimeout;
function scheduleValidation() {
    clearTimeout(validationTimeout);
    validationTimeout = setTimeout(() => {
        validateForm();
    }, 300);
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    const formInputs = document.querySelectorAll('#planForm input, #planForm select, #planForm textarea');
    formInputs.forEach(input => {
        input.addEventListener('input', scheduleValidation);
        input.addEventListener('change', scheduleValidation);
    });
    
    // Initialize character count
    const descInput = document.getElementById('subscription_plan_description');
    const countElement = document.getElementById('descriptionCount');
    countElement.textContent = descInput.value.length;
    
    descInput.addEventListener('input', function() {
        countElement.textContent = this.value.length;
        scheduleValidation();
    });
});

// Show validation errors on form submit
document.getElementById('planForm').addEventListener('submit', function(e) {
    if (!validateForm()) {
        e.preventDefault();
        const validationDiv = document.getElementById('formValidation');
       
        // Scroll to top of modal
        validationDiv.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
});

// Reset validation when modal is closed
document.getElementById('planModal').addEventListener('hidden.bs.modal', function() {
    // Clear all validation states
    const formInputs = document.querySelectorAll('#planForm input, #planForm select, #planForm textarea');
    formInputs.forEach(input => {
        input.classList.remove('is-invalid', 'is-valid');
    });
    
    // Hide validation message
    document.getElementById('formValidation').classList.add('d-none');
    
    // Reset form
    document.getElementById('planForm').reset();
    
    // Reset character count
    document.getElementById('descriptionCount').textContent = '0';
    
    // Enable submit button when modal closes (for next open)
    document.getElementById('submitPlanBtn').disabled = false;
});

// When modal opens, enable submit button initially
document.getElementById('planModal').addEventListener('show.bs.modal', function() {
    // Enable submit button when modal opens
    document.getElementById('submitPlanBtn').disabled = false;
    
    // Clear any previous validation states
    const formInputs = document.querySelectorAll('#planForm input, #planForm select, #planForm textarea');
    formInputs.forEach(input => {
        input.classList.remove('is-invalid', 'is-valid');
    });
    
    // Hide validation message
    document.getElementById('formValidation').classList.add('d-none');
});


document.addEventListener('DOMContentLoaded', function() {
    // Remove inline event handlers and replace with consistent ones
    const nameInput = document.getElementById('subscription_plan_name');
    const typeInput = document.getElementById('subscription_plan_type');
    const priceInput = document.getElementById('subscription_plan_price');
    const descInput = document.getElementById('subscription_plan_description');
    const creditsInput = document.getElementById('subscription_plan_credits');
    const gmbInput = document.getElementById('subscription_plan_gmb_searches');
    const companyInput = document.getElementById('subscription_plan_company_searches');
    const googleInput = document.getElementById('subscription_plan_google_searches');
    
    // Remove existing inline handlers
    nameInput.removeAttribute('oninput');
    typeInput.removeAttribute('onchange');
    priceInput.removeAttribute('oninput');
    descInput.removeAttribute('oninput');
    if (creditsInput) creditsInput.removeAttribute('oninput');
    if (gmbInput) gmbInput.removeAttribute('oninput');
    if (companyInput) companyInput.removeAttribute('oninput');
    if (googleInput) googleInput.removeAttribute('oninput');
    
    // Add consistent event listeners
    const allInputs = [nameInput, typeInput, priceInput, descInput, creditsInput, gmbInput, companyInput, googleInput];
    allInputs.forEach(input => {
        if (input) {
            input.addEventListener('input', scheduleValidation);
            input.addEventListener('change', scheduleValidation);
        }
    });
    
    // Module access checkboxes
    const moduleCheckboxes = document.querySelectorAll('input[type="checkbox"]');
    moduleCheckboxes.forEach(checkbox => {
        checkbox.removeAttribute('onchange');
        checkbox.addEventListener('change', scheduleValidation);
    });
});
