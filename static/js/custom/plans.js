// plans.js - Complete version with fixed delete functionality and Active column removed
$(document).ready(function() {
    let planTable;
    let isEditMode = false;
    let currentEditPlanId = null;
    
    // Get the current base URL
    const getBaseUrl = () => {
        return window.location.origin;
    };
    
    // Get CSRF token from cookies
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
    
    const csrftoken = getCookie('csrftoken');
    
    // CSRF setup for AJAX
    $.ajaxSetup({
        beforeSend: function(xhr, settings) {
            if (!this.crossDomain) {
                xhr.setRequestHeader("X-CSRFToken", csrftoken);
            }
        }
    });

    // Initialize DataTable
    function initializeDataTable() {
        const plansDataUrl = getBaseUrl() + '/subscriptions/admin/plans/data/';
        console.log('Loading DataTable from:', plansDataUrl);
        
        planTable = $('#planTable').DataTable({
            "pageLength": 10,
            "responsive": true,
            "ajax": {
                "url": plansDataUrl,
                "dataSrc": "data",
                "error": function(xhr, status, error) {
                    console.error('DataTable AJAX Error:', {
                        status: status,
                        error: error,
                        response: xhr.responseText,
                        url: plansDataUrl
                    });
                    showAlert('Error loading plans data. Please check console for details.', 'error');
                }
            },
            "columns": [
                { 
                    "data": "id",
                    "className": "fw-bold"
                },
                { 
                    "data": "name",
                    "className": "fw-medium"
                },
                { 
                    "data": "type",
                    "render": function(data) {
                        const badgeClass = data === 'CREDIT' ? 'bg-primary' : 'bg-info';
                        return `<span class="badge ${badgeClass}">${data}</span>`;
                    }
                },
                { 
                    "data": "price",
                    "render": function(data) {
                        return '<span class="fw-bold text-success">$' + parseFloat(data).toFixed(2) + '</span>';
                    }
                },
                { 
                    "data": null,
                    "render": function(data) {
                        if (data.type === 'CREDIT') {
                            return `<span class="text-primary fw-medium">${data.credits} credits</span>`;
                        } else {
                            return `
                                <div class="small">
                                    <div><i class="bi bi-shop me-1"></i> ${data.gmb_searches} GMB</div>
                                    <div><i class="bi bi-buildings me-1"></i> ${data.company_searches} Company</div>
                                    <div><i class="bi bi-google me-1"></i> ${data.google_searches} Google</div>
                                </div>
                            `;
                        }
                    }
                },
                {
                    "data": null,
                    "render": function(data) {
                        return `
                            <div class="btn-group">
                                <button class="btn btn-sm btn-outline-primary edit-plan me-1" data-id="${data.id}" title="Edit Plan">
                                    <i class="bi bi-pencil"></i> Edit
                                </button>
                                <button class="btn btn-sm btn-outline-danger delete-plan" data-id="${data.id}" data-name="${data.name}" title="Delete Plan">
                                    <i class="bi bi-trash"></i> Delete
                                </button>
                            </div>
                        `;
                    }
                }
            ],
            "language": {
                "emptyTable": "No plans found. Click 'Create New Plan' to get started!",
                "loadingRecords": "Loading plans...",
                "processing": "Processing...",
                "zeroRecords": "No matching plans found"
            }
        });
    }
    
    // Initialize DataTable
    initializeDataTable();
    
    // Show/hide plan type specific fields
    $('#subscription_plan_type').on('change', function() {
        $('.plan-fields').hide();
        const planType = $(this).val();
        
        if (planType === 'CREDIT') {
            $('#creditFields').show();
        } else if (planType === 'FIXED') {
            $('#fixedFields').show();
        }
    });
    
    // Handle CREATE button click
    $('.btn-create').on('click', function() {
        resetPlanModal();
        isEditMode = false;
        currentEditPlanId = null;
        $('#planModalLabel').text('Create New Subscription Plan');
        $('#submitPlanBtn').text('Create Plan');
        $('#planModal').modal('show');
    });
    
    // Handle EDIT plan
    $(document).on('click', '.edit-plan', function() {
        const planId = $(this).data('id');
        console.log('Editing plan ID:', planId);
        
        // Show loading state
        showAlert('Loading plan details...', 'info');
        
        // Fetch plan details directly from edit endpoint
        const getPlanUrl = getBaseUrl() + '/subscriptions/admin/plans/edit/' + planId + '/';
        
        $.ajax({
            url: getPlanUrl,
            type: 'GET',
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            },
            success: function(plan) {
                // Populate modal with plan data
                populatePlanModal(plan);
                // Set edit mode
                isEditMode = true;
                currentEditPlanId = planId;
                $('#planModalLabel').text('Edit Plan: ' + plan.name);
                $('#submitPlanBtn').text('Update Plan');
                // Show modal
                $('#planModal').modal('show');
            },
            error: function(xhr, status, error) {
                console.error('Error fetching plan details:', error);
                showAlert('Error loading plan details. Please try again.', 'error');
            }
        });
    });
    
    // Reset modal to create mode
    function resetPlanModal() {
        $('#planForm')[0].reset();
        $('.plan-fields').hide();
        $('#planStatusField').hide();
        isEditMode = false;
        currentEditPlanId = null;
    }
    
    // Populate modal with plan data
    function populatePlanModal(plan) {
        console.log('Populating modal with:', plan);
        
        // Populate form fields
        $('#subscription_plan_name').val(plan.name);
        $('#subscription_plan_type').val(plan.type);
        $('#subscription_plan_description').val(plan.description || '');
        $('#subscription_plan_price').val(plan.price);
        
        // Set checkboxes
        $('#subscription_plan_has_gmb_access').prop('checked', plan.has_gmb_access);
        $('#subscription_plan_has_company_access').prop('checked', plan.has_company_access);
        $('#subscription_plan_has_google_search_access').prop('checked', plan.has_google_search_access);
        
        // Show/hide plan type specific fields and populate them
        $('.plan-fields').hide();
        if (plan.type === 'CREDIT') {
            $('#creditFields').show();
            $('#subscription_plan_credits').val(plan.credits);
        } else if (plan.type === 'FIXED') {
            $('#fixedFields').show();
            $('#subscription_plan_gmb_searches').val(plan.gmb_searches);
            $('#subscription_plan_company_searches').val(plan.company_searches);
            $('#subscription_plan_google_searches').val(plan.google_searches);
        }
    }
    
    // Handle form submission for CREATE/EDIT
    $('#planForm').on('submit', function(e) {
        e.preventDefault();
        
        const submitBtn = $('#submitPlanBtn');
        const submitText = $('#submitBtnText');
        const spinner = $('#submitSpinner');
        
        // Basic validation
        const planName = $('#subscription_plan_name').val().trim();
        const planType = $('#subscription_plan_type').val();
        const planPrice = $('#subscription_plan_price').val();
        
        if (!planName) {
            showAlert('Please enter a plan name', 'error');
            return;
        }
        
        if (!planType) {
            showAlert('Please select a plan type', 'error');
            return;
        }
        
        if (!planPrice || parseFloat(planPrice) <= 0) {
            showAlert('Please enter a valid price', 'error');
            return;
        }
        
        // Show loading state
        submitBtn.prop('disabled', true);
        submitText.text(isEditMode ? 'Updating...' : 'Creating...');
        spinner.show();
        
        // Prepare form data
        let formData = {
            'subscription_plan_name': planName,
            'subscription_plan_type': planType,
            'subscription_plan_description': $('#subscription_plan_description').val().trim(),
            'subscription_plan_price': parseFloat(planPrice),
            'subscription_plan_has_gmb_access': $('#subscription_plan_has_gmb_access').is(':checked'),
            'subscription_plan_has_company_access': $('#subscription_plan_has_company_access').is(':checked'),
            'subscription_plan_has_google_search_access': $('#subscription_plan_has_google_search_access').is(':checked'),
        };
        
        // Add plan type specific fields
        if (planType === 'CREDIT') {
            const credits = $('#subscription_plan_credits').val();
            if (!credits || parseInt(credits) <= 0) {
                showAlert('Please enter a valid number of credits', 'error');
                submitBtn.prop('disabled', false);
                submitText.text(isEditMode ? 'Update Plan' : 'Create Plan');
                spinner.hide();
                return;
            }
            formData.subscription_plan_credits = parseInt(credits);
        } else if (planType === 'FIXED') {
            formData.subscription_plan_gmb_searches = parseInt($('#subscription_plan_gmb_searches').val()) || 0;
            formData.subscription_plan_company_searches = parseInt($('#subscription_plan_company_searches').val()) || 0;
            formData.subscription_plan_google_searches = parseInt($('#subscription_plan_google_searches').val()) || 0;
        }
        
        let apiUrl, requestConfig;
        
        if (isEditMode) {
            apiUrl = getBaseUrl() + '/subscriptions/admin/plans/edit/' + currentEditPlanId + '/';
            requestConfig = {
                url: apiUrl,
                type: 'POST',
                data: JSON.stringify(formData),
                contentType: 'application/json',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrftoken
                }
            };
        } else {
            apiUrl = getBaseUrl() + '/subscriptions/admin/plans/create/';
            requestConfig = {
                url: apiUrl,
                type: 'POST',
                data: JSON.stringify(formData),
                contentType: 'application/json',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrftoken
                }
            };
        }
        
        console.log('Sending AJAX request to:', apiUrl);
        console.log('Form data:', formData);
        
        // Send AJAX request
        $.ajax(requestConfig)
        .done(function(response) {
            console.log('Success response:', response);
            
            if (response.success) {
                $('#planModal').modal('hide');
                showToast('success', response.message);
                resetPlanModal();
                planTable.ajax.reload(null, false);
            } else {
                showAlert(response.message, 'error');
            }
        })
        .fail(function(xhr, status, error) {
            console.error('AJAX Error Details:', {
                status: status,
                error: error,
                response: xhr.responseText,
                statusCode: xhr.status,
                url: apiUrl
            });
            
            let errorMsg = isEditMode ? 'Error updating plan. ' : 'Error creating plan. ';
            if (xhr.status === 404) {
                errorMsg += 'URL not found. Please check if the server is running and URLs are configured correctly.';
            } else if (xhr.status === 500) {
                try {
                    const serverResponse = JSON.parse(xhr.responseText);
                    if (serverResponse.message) {
                        errorMsg += serverResponse.message;
                    } else {
                        errorMsg += 'Server error. Please check the server logs.';
                    }
                } catch (e) {
                    errorMsg += 'Server error. Please check the server logs.';
                }
            } else if (xhr.responseJSON && xhr.responseJSON.message) {
                errorMsg += xhr.responseJSON.message;
            } else {
                errorMsg += 'Please try again.';
            }
            
            showAlert(errorMsg, 'error');
        })
        .always(function() {
            submitBtn.prop('disabled', false);
            submitText.text(isEditMode ? 'Update Plan' : 'Create Plan');
            spinner.hide();
        });
    });
    
    // Handle DELETE plan with toast notifications - FIXED VERSION
    $(document).on('click', '.delete-plan', function(e) {
        e.preventDefault();
        e.stopPropagation();
        
        const planId = $(this).data('id');
        const planName = $(this).data('name') || 'this plan';
        
        console.log('Delete clicked for plan ID:', planId, 'Name:', planName);
        
        // Show confirmation dialog
        if (confirm(`Are you sure you want to delete the plan "${planName}"? This action cannot be undone!`)) {
            deletePlan(planId, planName);
        }
    });
    
    // Delete plan function with toast notifications - FIXED VERSION
    function deletePlan(planId, planName) {
        console.log('Deleting plan ID:', planId);
        
        // Show loading toast
        const loadingToast = showToast('info', `Deleting plan "${planName}"...`, true);
        
        const deletePlanUrl = getBaseUrl() + '/subscriptions/admin/plans/delete/' + planId + '/';
        
        console.log('Delete URL:', deletePlanUrl);
        
        $.ajax({
            url: deletePlanUrl,
            type: 'POST',
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': csrftoken
            },
            success: function(response) {
                console.log('Delete success response:', response);
                
                if (response.success) {
                    // Hide loading toast
                    if (loadingToast && loadingToast.hide) {
                        loadingToast.hide();
                    }
                    
                    // Show success toast
                    showToast('success', response.message || `Plan "${planName}" has been deleted successfully!`);
                    
                    // Reload DataTable
                    if (planTable && typeof planTable.ajax.reload === 'function') {
                        planTable.ajax.reload(null, false);
                    } else {
                        location.reload(); // Fallback reload
                    }
                } else {
                    showToast('error', response.message || 'Error deleting plan.');
                }
            },
            error: function(xhr, status, error) {
                console.error('Delete AJAX Error:', {
                    status: status,
                    error: error,
                    response: xhr.responseText,
                    statusCode: xhr.status
                });
                
                // Hide loading toast
                if (loadingToast && loadingToast.hide) {
                    loadingToast.hide();
                }
                
                let errorMsg = 'Error deleting plan. ';
                if (xhr.status === 404) {
                    errorMsg += 'Plan not found.';
                } else if (xhr.status === 500) {
                    try {
                        const serverResponse = JSON.parse(xhr.responseText);
                        if (serverResponse.message) {
                            errorMsg += serverResponse.message;
                        } else {
                            errorMsg += 'Server error. Please check the server logs.';
                        }
                    } catch (e) {
                        errorMsg += 'Server error. Please check the server logs.';
                    }
                } else if (xhr.responseJSON && xhr.responseJSON.message) {
                    errorMsg += xhr.responseJSON.message;
                } else {
                    errorMsg += 'Please try again.';
                }
                
                // Show error toast
                showToast('error', errorMsg);
            }
        });
    }
    
    // Reset form when modal is closed
    $('#planModal').on('hidden.bs.modal', function() {
        resetPlanModal();
    });
    
    // Show alert function (for form validations)
    function showAlert(message, type) {
        const alertClass = type === 'success' ? 'alert-success' : 
                          type === 'error' ? 'alert-danger' : 
                          type === 'warning' ? 'alert-warning' : 'alert-info';
        
        const iconClass = type === 'success' ? 'bi-check-circle' : 
                         type === 'error' ? 'bi-exclamation-triangle' : 
                         type === 'warning' ? 'bi-exclamation-triangle' : 'bi-info-circle';
        
        const alertHtml = `
            <div class="alert ${alertClass} alert-dismissible fade show shadow" role="alert">
                <i class="bi ${iconClass} me-2"></i>
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        // Remove existing alerts
        $('.alert-container').empty();
        
        // Add new alert
        $('.alert-container').append(alertHtml);
        
        // Auto remove after 5 seconds
        setTimeout(function() {
            $('.alert').fadeOut(300, function() {
                $(this).remove();
            });
        }, 5000);
    }
    
    // Show toast notification function - FIXED VERSION
    function showToast(type, message, loading = false) {
        // Create toast container if it doesn't exist
        let toastContainer = $('#toastContainer');
        if (toastContainer.length === 0) {
            toastContainer = $('<div id="toastContainer" class="toast-container position-fixed top-0 end-0 p-3" style="z-index: 9999"></div>');
            $('body').append(toastContainer);
        }
        
        // Create unique ID for each toast
        const toastId = 'toast-' + Date.now();
        
        // Define toast styles based on type
        let toastClass, iconClass, title;
        switch(type) {
            case 'success':
                toastClass = 'bg-success text-white';
                iconClass = 'bi-check-circle-fill';
                title = 'Success';
                break;
            case 'error':
                toastClass = 'bg-danger text-white';
                iconClass = 'bi-exclamation-triangle-fill';
                title = 'Error';
                break;
            case 'warning':
                toastClass = 'bg-warning text-dark';
                iconClass = 'bi-exclamation-triangle-fill';
                title = 'Warning';
                break;
            case 'info':
                toastClass = 'bg-info text-white';
                iconClass = 'bi-info-circle-fill';
                title = loading ? 'Processing' : 'Information';
                break;
            default:
                toastClass = 'bg-primary text-white';
                iconClass = 'bi-info-circle-fill';
                title = 'Notification';
        }
        
        const toastHtml = `
            <div id="${toastId}" class="toast align-items-center ${toastClass} border-0" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">
                        <i class="bi ${iconClass} me-2"></i>
                        ${message}
                    </div>
                    ${!loading ? `
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                    ` : ''}
                </div>
            </div>
        `;
        
        // Append toast to container
        toastContainer.append(toastHtml);
        
        // FIX: Use proper delay values - never use boolean for delay
        const toastConfig = {
            autohide: !loading
        };
        
        // Only add delay if not loading and autohide is true
        if (!loading && toastConfig.autohide) {
            toastConfig.delay = 5000; // 5 seconds in milliseconds (number)
        }
        
        // Initialize and show toast
        const toastElement = $('#' + toastId);
        const toast = new bootstrap.Toast(toastElement, toastConfig);
        
        toast.show();
        
        // For loading toasts, return the toast instance so it can be hidden later
        if (loading) {
            return toast;
        }
        
        // Remove toast from DOM after it's hidden
        toastElement.on('hidden.bs.toast', function() {
            $(this).remove();
        });
        
        return toast;
    }
});