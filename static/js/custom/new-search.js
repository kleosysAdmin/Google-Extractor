document.addEventListener('DOMContentLoaded', function () {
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

    // --- LOGIC TO MANAGE EXTRACTOR DROPDOWN BASED ON TABS ---
    const extractorTypeSelect = document.getElementById('extractor-type');
    const extractorSelectContainer = extractorTypeSelect.closest('.row.mb-4');
    const allTabs = document.querySelectorAll('#searchTypeTab button[data-bs-toggle="tab"]');

    function updateExtractorUIForTab(activeTabId) {
        extractorSelectContainer.style.display = 'block';

        const allOptions = extractorTypeSelect.querySelectorAll('option');

        if (activeTabId === 'all-extractors-tab') {
            allOptions.forEach(opt => {
                opt.hidden = (opt.value !== 'all');
            });
            extractorTypeSelect.value = 'all';

        } else {
            allOptions.forEach(opt => {
                opt.hidden = (opt.value === 'all');
            });
            if (extractorTypeSelect.value === 'all') {
                extractorTypeSelect.value = 'search';
            }
        }

        extractorTypeSelect.dispatchEvent(new Event('change'));
    }

    allTabs.forEach(tab => {
        tab.addEventListener('show.bs.tab', function (event) {
            updateExtractorUIForTab(event.target.id);
        });
    });

    const singleSearchForm = document.getElementById('single-search-form');
    const bulkSearchForm = document.getElementById('bulk-search-form');
    const allExtractorsForm = document.getElementById('all-extractors-form');

    // API URLs for different extractors
    const API_URLS = {
        search: {
            single: '/search/api/jobs/',
            bulk: '/search/api/jobs/multi/',
            all_bulk: '/search/api/bulk/all/' // All extractors bulk API
        },
        gmb: {
            single: '/gmb/api/start-scrape/',
            bulk: '/gmb/api/start-bulk-scrape/'
        },
        company: {
            single: '/company/api/search/start/',
            bulk: '/company/api/bulk/start/'
        }
    };

    // Show/hide extractor-specific fields
    function toggleExtractorFields() {
        const selectedExtractor = extractorTypeSelect.value;

        // Hide all specific fields first
        document.querySelectorAll('.extractor-specific-fields').forEach(field => {
            field.style.display = 'none';
        });
    }

    extractorTypeSelect.addEventListener('change', toggleExtractorFields);

    // --- SINGLE SEARCH FORM LOGIC ---
    singleSearchForm.addEventListener('submit', async function (event) {
        event.preventDefault();

        const singleSubmitBtn = document.getElementById('start-single-search-btn');
        const singleSpinner = document.getElementById('single-submit-spinner');
        const singleErrorAlert = document.getElementById('single-form-error-alert');
        const keyword = document.getElementById('single-keyword-input').value.trim();
        const selectedExtractor = extractorTypeSelect.value;

        if (!keyword) {
            singleErrorAlert.textContent = 'Please enter a search keyword';
            singleErrorAlert.classList.remove('d-none');
            return;
        }

        singleSubmitBtn.disabled = true;
        singleSpinner.classList.remove('d-none');
        singleErrorAlert.classList.add('d-none');

        try {
            let response, result;
            let redirectUrl = '';

            switch (selectedExtractor) {
                case 'search':
                    response = await fetch(API_URLS.search.single, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-CSRFToken': csrftoken
                        },
                        body: JSON.stringify({
                            keyword: keyword
                        })
                    });
                    result = await response.json();
                    if (response.ok && result.id) {
                        redirectUrl = `/search/job/${result.id}/`;
                    }
                    break;

                case 'gmb':
                    response = await fetch(API_URLS.gmb.single, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
                        body: JSON.stringify({ query: keyword, keyword: keyword })
                    });
                    if (response.ok) {
                        const result = await response.json();
                        // Redirect to GMB history detail page using search_history_id
                        if (result.search_history_id) {
                            window.location.href = `/gmb/history/${result.search_history_id}/`;
                        } else {
                            // Fallback to history list if no search_history_id
                            window.location.href = '/gmb/history/';
                        }
                    } else {
                        const result = await response.json();
                        throw new Error(result.message || 'Failed to start GMB job.');
                    }
                    return;

                case 'company':
                    const maxResults = document.getElementById('max-results').value || 50;
                    response = await fetch(API_URLS.company.single, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'X-CSRFToken': csrftoken
                        },
                        body: JSON.stringify({
                            company_name: keyword,
                        })
                    });
                    result = await response.json();
                    if (response.ok && result.query_id) {
                        redirectUrl = `/company/status/${result.query_id}/`;
                    }
                    break;

                case 'all':
                    // Start all three extractors
                    await startAllExtractors(keyword);
                    singleSubmitBtn.disabled = false;
                    singleSpinner.classList.add('d-none');
                    return;

                default:
                    throw new Error('Invalid extractor selection');
            }

            if (!response.ok) {
                throw new Error(result.error || result.message || `Server error: ${response.status}`);
            }

            if (redirectUrl) {
                window.location.href = redirectUrl;
            }

        } catch (error) {
            console.error("Single search submission failed:", error);
            singleErrorAlert.textContent = `Error: ${error.message}`;
            singleErrorAlert.classList.remove('d-none');
            singleSubmitBtn.disabled = false;
            singleSpinner.classList.add('d-none');
        }
    });

    bulkSearchForm.addEventListener('submit', async function (event) {
        event.preventDefault();

        const bulkSubmitBtn = document.getElementById('start-bulk-search-btn');
        const bulkSpinner = document.getElementById('bulk-submit-spinner');
        const bulkErrorAlert = document.getElementById('bulk-form-error-alert');
        const selectedExtractor = extractorTypeSelect.value;
        const fileInput = document.getElementById('file-input');
        const keywordsInput = document.getElementById('keywords-input');

        // Check if either keywords or file is provided
        const hasKeywords = keywordsInput && keywordsInput.value.trim();
        const hasFile = fileInput && fileInput.files[0];

        if (!hasKeywords && !hasFile) {
            bulkErrorAlert.textContent = 'Please provide keywords in the textarea or upload a file for bulk search.';
            bulkErrorAlert.classList.remove('d-none');
            return;
        }

        bulkSubmitBtn.disabled = true;
        bulkSpinner.classList.remove('d-none');
        bulkErrorAlert.classList.add('d-none');

        const formData = new FormData();

        // Add keywords if provided
        if (hasKeywords) {
            formData.append('keywords', keywordsInput.value.trim());
        }

        // Add file if provided
        if (hasFile) {
            formData.append('file', fileInput.files[0]);
        }

        try {
            let response, result;
            let apiUrl = '';
            let requestOptions = {};

            console.log('Starting bulk search for:', selectedExtractor);

            switch (selectedExtractor) {
                case 'search':
                    apiUrl = API_URLS.search.bulk;
                    requestOptions = {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrftoken
                        },
                        body: formData
                    };
                    break;

                case 'gmb':
                    apiUrl = API_URLS.gmb.bulk;
                    requestOptions = {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrftoken
                        },
                        body: formData
                    };
                    break;

                case 'company':
                    apiUrl = API_URLS.company.bulk;
                    requestOptions = {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrftoken
                        },
                        body: formData
                    };
                    break;

                case 'all':
                    throw new Error('All Extractors bulk logic not implemented in this snippet.');

                default:
                    throw new Error('Invalid extractor selection');
            }

            response = await fetch(apiUrl, requestOptions);

            console.log('Response status:', response.status);

            if (!response.ok) {
                const errorData = await response.json();
                console.error('Server error response:', errorData);
                throw new Error(`Server error: ${response.status} - ${errorData.error || JSON.stringify(errorData)}`);
            }

            result = await response.json();
            console.log('Bulk search result:', result);

            if (result.error) {
                throw new Error(result.error);
            }

            // Redirect handling
            if (selectedExtractor === 'gmb') {
                // Always send user to GMB datatable page after starting bulk GMB jobs
                window.location.href = '/gmb/history/';
                return;
            }

            if (result.job_id) {
                // Handle different extractors' redirect URLs
                if (selectedExtractor === 'company') {
                    const redirectUrl = `/company/bulk/status/${result.job_id}/`;
                    window.location.href = redirectUrl;
                } else {
                    // Search extractor ke liye bhi redirect karo, modal nahi
                    const redirectUrl = `/search/`; // Ya appropriate page
                    window.location.href = redirectUrl;
                }
            } else if (selectedExtractor === 'search' && result.length > 0) {
                // For search extractor, redirect to results page to see the batch
                window.location.href = '/results/search-extractor/';
            } else {
                // Default redirect agar koi aur case ho
                const redirectUrl = `/search/`; // Ya appropriate page
                window.location.href = redirectUrl;
            }

        } catch (error) {
            console.error("Bulk search submission failed:", error);
            bulkErrorAlert.textContent = `${error.message}`;
            bulkErrorAlert.classList.remove('d-none');
            bulkSubmitBtn.disabled = false;
            bulkSpinner.classList.add('d-none');
        }
    });


    // --- ALL EXTRACTORS FORM LOGIC ---
    allExtractorsForm.addEventListener('submit', async function (event) {
        event.preventDefault();

        const allExtractorsBtn = document.getElementById('start-all-extractors-btn');
        const allExtractorsSpinner = document.getElementById('all-extractors-spinner');
        const allExtractorsError = document.getElementById('all-extractors-error-alert');

        const fileInput = document.getElementById('all-extractors-file');

        if (!fileInput.files[0]) {
            allExtractorsError.textContent = 'Please select a file';
            allExtractorsError.classList.remove('d-none');
            return;
        }

        allExtractorsBtn.disabled = true;
        allExtractorsSpinner.classList.remove('d-none');
        allExtractorsError.classList.add('d-none');

        const formData = new FormData();
        formData.append('file', fileInput.files[0]);

        try {
            console.log('Starting all extractors bulk processing...');

            const response = await fetch(API_URLS.search.all_bulk, {
                method: 'POST',
                body: formData
            });

            console.log('All extractors response status:', response.status);

            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`Server error: ${response.status} - ${errorText}`);
            }

            const result = await response.json();
            console.log('All extractors result:', result);
            const searchResult = result.results.search_extractor;
            const gmbResult = result.results.gmb_extractor;
            const companyResult = result.results.company_extractor;

            if (searchResult.status === 'started' && gmbResult.status === 'started' && companyResult.status === 'started') {
                console.log("All jobs started. Creating combined entry...");
                await createCombinedSearchJob(
                    searchResult.batch_id,
                    gmbResult.bulk_job_id,
                    companyResult.job_id
                );
            } else {
                console.warn('One or more extractors failed to start, so no combined job was created.');
            }
            // Show comprehensive results
            showAllExtractorsBulkResults(result);

        } catch (error) {
            console.error("All extractors bulk failed:", error);
            allExtractorsError.textContent = `Error: ${error.message}`;
            allExtractorsError.classList.remove('d-none');
            allExtractorsBtn.disabled = false;
            allExtractorsSpinner.classList.add('d-none');
        }
    });

    // Helper function to start all extractors for single search
    async function startAllExtractors(keyword) {
        const results = {
            search: {
                status: 'pending',
                data: null
            },
            gmb: {
                status: 'pending',
                data: null
            },
            company: {
                status: 'pending',
                data: null
            }
        };

        try {
            // Start Search Extractor
            try {
                const searchResponse = await fetch(API_URLS.search.single, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrftoken
                    },
                    body: JSON.stringify({
                        keyword: keyword
                    })
                });
                results.search.data = await searchResponse.json();
                results.search.status = searchResponse.ok ? 'success' : 'failed';
            } catch (e) {
                results.search.status = 'failed';
                results.search.error = e.message;
            }

            // Start GMB Extractor
            try {
                const gmbResponse = await fetch(API_URLS.gmb.single, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrftoken
                    },
                    body: JSON.stringify({
                        query: keyword,
                        keyword: keyword
                    })
                });
                results.gmb.data = await gmbResponse.json();
                results.gmb.status = gmbResponse.ok ? 'success' : 'failed';
            } catch (e) {
                results.gmb.status = 'failed';
                results.gmb.error = e.message;
            }

            // Start Company Extractor
            try {
                const companyResponse = await fetch(API_URLS.company.single, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrftoken
                    },
                    body: JSON.stringify({
                        company_name: keyword,
                    })
                });
                results.company.data = await companyResponse.json();
                results.company.status = companyResponse.ok ? 'success' : 'failed';
            } catch (e) {
                results.company.status = 'failed';
                results.company.error = e.message;
            }

            showAllExtractorsResults(results, keyword);

        } catch (error) {
            console.error('Error starting all extractors:', error);
            showAllExtractorsResults(results, keyword);
        }
    }

    async function createCombinedSearchJob(searchBatchId, gmbBatchId, companyBatchId) {
        try {
            // Combined job create karne wala API endpoint
            const response = await fetch('/combined/api/create/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrftoken // Yeh token zaroori hai
                },
                body: JSON.stringify({
                    'search_batch_id': searchBatchId,
                    'gmb_batch_id': gmbBatchId,
                    'company_batch_id': companyBatchId
                })
            });

            if (!response.ok) {
                const errorData = await response.json();
                console.error('Failed to create combined search record:', errorData.message);
            } else {
                const data = await response.json();
                console.log('Successfully created combined search record:', data);
            }
        } catch (error) {
            console.error('Error while creating combined search record:', error);
        }
    }


    // Helper function to start all extractors for bulk search
    async function startAllBulkExtractors(formData) {
        const results = {
            search: {
                status: 'pending',
                data: null
            },
            gmb: {
                status: 'pending',
                data: null
            },
            company: {
                status: 'pending',
                data: null
            }
        };

        try {
            // Start Search Extractor
            try {
                console.log('Starting Search Extractor bulk...');
                const searchResponse = await fetch(API_URLS.search.bulk, {
                    method: 'POST',
                    body: formData
                });
                if (searchResponse.ok) {
                    results.search.data = await searchResponse.json();
                    results.search.status = 'success';
                } else {
                    results.search.status = 'failed';
                    results.search.error = `HTTP ${searchResponse.status}`;
                }
            } catch (e) {
                results.search.status = 'failed';
                results.search.error = e.message;
            }

            // Start GMB Extractor
            try {
                console.log('Starting GMB Extractor bulk...');
                const gmbResponse = await fetch(API_URLS.gmb.bulk, {
                    method: 'POST',
                    body: formData
                });
                if (gmbResponse.ok) {
                    results.gmb.data = await gmbResponse.json();
                    results.gmb.status = 'success';
                } else {
                    results.gmb.status = 'failed';
                    results.gmb.error = `HTTP ${gmbResponse.status}`;
                }
            } catch (e) {
                results.gmb.status = 'failed';
                results.gmb.error = e.message;
            }

            // Start Company Extractor
            try {
                console.log('Starting Company Extractor bulk...');
                const companyFormData = new FormData();

                // Copy data from original formData
                if (formData.get('keywords')) {
                    companyFormData.append('keywords', formData.get('keywords'));
                }
                if (formData.get('file')) {
                    companyFormData.append('file', formData.get('file'));
                }

                const companyResponse = await fetch(API_URLS.company.bulk, {
                    method: 'POST',
                    body: companyFormData
                });

                if (companyResponse.ok) {
                    results.company.data = await companyResponse.json();
                    results.company.status = 'success';
                } else {
                    results.company.status = 'failed';
                    results.company.error = `HTTP ${companyResponse.status}`;
                }
            } catch (e) {
                results.company.status = 'failed';
                results.company.error = e.message;
            }

            showBulkAllExtractorsResults(results);

        } catch (error) {
            console.error('Error starting all bulk extractors:', error);
            showBulkAllExtractorsResults(results);
        }
    }

    // Show results modal for GMB searches
    function showGMBResults(result) {
        const modalBody = document.getElementById('resultsModalBody');
        const modal = new bootstrap.Modal(document.getElementById('resultsModal'));

        let content = `
            <div class="alert alert-success">
                <h6><i class="bi bi-check-circle me-2"></i>GMB Search Started Successfully</h6>
                <p class="mb-1"><strong>Job ID:</strong> ${result.job_id || 'N/A'}</p>
                <p class="mb-0"><strong>Status:</strong> ${result.status || 'Started'}</p>
            </div>
        `;

        if (result.status === 'from_cache_with_background' && result.data) {
            content += `
                <div class="alert alert-info">
                    <h6><i class="bi bi-info-circle me-2"></i>Using Cached Data</h6>
                    <p>${result.message}</p>
                    <p>New data is being fetched in the background.</p>
                </div>
                <div class="mt-3">
                    <h6>Cached Results (${result.data.length} businesses):</h6>
                    <div class="table-responsive" style="max-height: 300px;">
                        <table class="table table-sm table-striped">
                            <thead class="table-light">
                                <tr>
                                    <th>Business Name</th>
                                    <th>Address</th>
                                    <th>Phone</th>
                                </tr>
                            </thead>
                            <tbody>
            `;

            result.data.slice(0, 10).forEach(lead => {
                content += `
                    <tr>
                        <td>${lead.business_leads_name || 'N/A'}</td>
                        <td>${lead.business_leads_address || 'N/A'}</td>
                        <td>${lead.business_leads_phone_number || 'N/A'}</td>
                    </tr>
                `;
            });

            if (result.data.length > 10) {
                content += `
                    <tr>
                        <td colspan="3" class="text-center text-muted">
                            ... and ${result.data.length - 10} more results
                        </td>
                    </tr>
                `;
            }

            content += `
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
        }

        content += `
            <div class="mt-3">
                <a href="/gmb/history/" class="btn btn-primary">
                    <i class="bi bi-eye me-1"></i> View GMB Dashboard
                </a>
               
            </div>
        `;

        modalBody.innerHTML = content;
        modal.show();
    }

    // Show results for all extractors (single search)
    function showAllExtractorsResults(results, keyword) {
        const modalBody = document.getElementById('resultsModalBody');
        const modal = new bootstrap.Modal(document.getElementById('resultsModal'));

        let content = `
            <h5><i class="bi bi-rocket-takeoff me-2"></i>All Extractors Started</h5>
            <p class="text-muted">Search query: "${keyword}"</p>
            <div class="row">
        `;

        const extractorInfo = [{
            name: 'Search Extractor',
            key: 'search',
            color: 'primary',
            icon: 'bi-google'
        }, {
            name: 'GMB Extractor',
            key: 'gmb',
            color: 'info',
            icon: 'bi-shop'
        }, {
            name: 'Company Extractor',
            key: 'company',
            color: 'warning',
            icon: 'bi-buildings'
        }];

        extractorInfo.forEach((info, index) => {
            const result = results[info.key];
            const isSuccess = result.status === 'success';

            content += `
                <div class="col-md-4 mb-3">
                    <div class="card h-100 border-${isSuccess ? 'success' : 'danger'}">
                        <div class="card-body text-center">
                            <span class="badge bg-${info.color} mb-2">
                                <i class="${info.icon} me-1"></i>${info.name}
                            </span>
                            <h6 class="card-title">Status: 
                                <span class="text-${isSuccess ? 'success' : 'danger'}">
                                    ${isSuccess ? 'Success' : 'Failed'}
                                </span>
                            </h6>
            `;

            if (isSuccess && result.data) {
                if (result.data.id) {
                    content += `<p class="small mb-1"><strong>Job ID:</strong> ${result.data.id}</p>`;
                }
                if (result.data.job_id) {
                    content += `<p class="small mb-1"><strong>Job ID:</strong> ${result.data.job_id}</p>`;
                }
                if (result.data.query_id) {
                    content += `<p class="small mb-1"><strong>Query ID:</strong> ${result.data.query_id}</p>`;
                }
            } else {
                content += `<p class="small text-danger">${result.error || 'Failed to start'}</p>`;
            }

            content += `</div></div></div>`;
        });

        content += `
            </div>
            <div class="alert alert-info mt-3">
                <i class="bi bi-info-circle me-2"></i>
                All extractors have been started. Check the respective dashboards for progress.
            </div>
            <div class="mt-3">
                <a href="/results/search-extractor/" class="btn btn-outline-primary btn-sm me-2">
                    <i class="bi bi-google me-1"></i>Search Dashboard
                </a>
                <a href="/gmb/history/" class="btn btn-outline-info btn-sm me-2">
                    <i class="bi bi-shop me-1"></i>GMB Dashboard
                </a>
                <a href="/company/results/" class="btn btn-outline-warning btn-sm">
                    <i class="bi bi-buildings me-1"></i>Company Dashboard
                </a>
                <button type="button" class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Close</button>
            </div>
        `;

        modalBody.innerHTML = content;
        modal.show();
    }

    // Show success message for bulk operations
    function showBulkSuccess(result, extractorType) {
        const modalBody = document.getElementById('resultsModalBody');
        const modal = new bootstrap.Modal(document.getElementById('resultsModal'));

        const extractorNames = {
            'search': 'Search Extractor',
            'gmb': 'GMB Extractor',
            'company': 'Company Extractor'
        };

        let content = `
            <div class="alert alert-success">
                <h5><i class="bi bi-check-circle me-2"></i>Bulk Search Started Successfully</h5>
                <p class="mb-1"><strong>Extractor:</strong> ${extractorNames[extractorType]}</p>
                <p class="mb-0"><strong>Status:</strong> ${result.status || result.message || 'Started'}</p>
            </div>
        `;

        // Add specific information based on extractor response
        if (result.job_id) {
            content += `<p><strong>Job ID:</strong> ${result.job_id}</p>`;
        }
        if (result.bulk_job_id) {
            content += `<p><strong>Bulk Job ID:</strong> ${result.bulk_job_id}</p>`;
        }
        if (result.job_ids) {
            content += `<p><strong>Individual Jobs:</strong> ${result.job_ids.length}</p>`;
        }
        if (result.total_keywords) {
            content += `<p><strong>Keywords Processed:</strong> ${result.total_keywords}</p>`;
        }
        if (result.total_companies) {
            content += `<p><strong>Companies Processed:</strong> ${result.total_companies}</p>`;
        }
        if (result.keywords) {
            content += `
                <div class="mt-2">
                    <strong>Sample Keywords:</strong>
                    <div class="small text-muted">${result.keywords.slice(0, 5).join(', ')}${result.keywords.length > 5 ? '...' : ''}</div>
                </div>
            `;
        }

        content += `
            <div class="mt-3">
                <a href="/search/" class="btn btn-primary">
                    <i class="bi bi-speedometer2 me-1"></i> Go to Dashboard
                </a>
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
            </div>
        `;

        modalBody.innerHTML = content;
        modal.show();

        // Re-enable the submit button
        document.getElementById('start-bulk-search-btn').disabled = false;
        document.getElementById('bulk-submit-spinner').classList.add('d-none');
    }

    // Show results for all bulk extractors
    function showBulkAllExtractorsResults(results) {
        const modalBody = document.getElementById('resultsModalBody');
        const modal = new bootstrap.Modal(document.getElementById('resultsModal'));

        let content = `
            <h5><i class="bi bi-rocket-takeoff me-2"></i>All Bulk Extractors Started</h5>
            <div class="row">
        `;

        const extractorInfo = [{
            name: 'Search Extractor',
            color: 'primary',
            icon: 'bi-google'
        }, {
            name: 'GMB Extractor',
            color: 'info',
            icon: 'bi-shop'
        }, {
            name: 'Company Extractor',
            color: 'warning',
            icon: 'bi-buildings'
        }];

        extractorInfo.forEach((info, index) => {
            const result = results[info.key];
            const isSuccess = result.status === 'success';

            content += `
                <div class="col-md-4 mb-3">
                    <div class="card h-100 border-${isSuccess ? 'success' : 'danger'}">
                        <div class="card-body text-center">
                            <span class="badge bg-${info.color} mb-2">
                                <i class="${info.icon} me-1"></i>${info.name}
                            </span>
                            <h6 class="card-title">Status: 
                                <span class="text-${isSuccess ? 'success' : 'danger'}">
                                    ${isSuccess ? 'Success' : 'Failed'}
                                </span>
                            </h6>
                            <p class="small text-muted">Bulk processing started</p>
                        </div>
                    </div>
                </div>
            `;
        });

        content += `
            </div>
            <div class="alert alert-info mt-3">
                <i class="bi bi-info-circle me-2"></i>
                All bulk extractors have been started. Check the respective dashboards for progress.
            </div>
            <div class="mt-3">
                <a href="/search/" class="btn btn-primary">
                    <i class="bi bi-speedometer2 me-1"></i> Go to Dashboard
                </a>
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
            </div>
        `;

        modalBody.innerHTML = content;
        modal.show();
    }

    // Show results for all extractors bulk processing
    function showAllExtractorsBulkResults(result) {
        const modalBody = document.getElementById('resultsModalBody');
        const modal = new bootstrap.Modal(document.getElementById('resultsModal'));

        let content = `
            <div class="alert alert-success">
                <h5><i class="bi bi-rocket-takeoff me-2"></i>All Extractors Started Successfully</h5>
                <p class="mb-0">All 3 extractors are now processing your data simultaneously.</p>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-4">
                    <div class="card text-center">
                        <div class="card-body">
                            <i class="bi bi-google fs-2 text-primary"></i>
                            <h6>Search Extractor</h6>
                            <span class="badge bg-${result.results.search_extractor.status === 'started' ? 'success' : 'danger'}">
                                ${result.results.search_extractor.status}
                            </span>
                            <p class="small mt-2">${result.results.search_extractor.count || 0} keywords</p>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card text-center">
                        <div class="card-body">
                            <i class="bi bi-shop fs-2 text-info"></i>
                            <h6>GMB Extractor</h6>
                            <span class="badge bg-${result.results.gmb_extractor.status === 'started' ? 'success' : 'danger'}">
                                ${result.results.gmb_extractor.status}
                            </span>
                            <p class="small mt-2">${result.results.gmb_extractor.count || 0} queries</p>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card text-center">
                        <div class="card-body">
                            <i class="bi bi-buildings fs-2 text-warning"></i>
                            <h6>Company Extractor</h6>
                            <span class="badge bg-${result.results.company_extractor.status === 'started' ? 'success' : 'danger'}">
                                ${result.results.company_extractor.status}
                            </span>
                            <p class="small mt-2">${result.results.company_extractor.count || 0} companies</p>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Add detailed information
        content += `
            <div class="card">
                <div class="card-header">
                    <h6 class="mb-0">Processing Details</h6>
                </div>
                <div class="card-body">
                    <table class="table table-sm">
                        <thead>
                            <tr>
                                <th>Extractor</th>
                                <th>Status</th>
                                <th>Items</th>
                                <th>Job IDs</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td><i class="bi bi-google me-1 text-primary"></i>Search</td>
                                <td><span class="badge bg-${result.results.search_extractor.status === 'started' ? 'success' : 'danger'}">${result.results.search_extractor.status}</span></td>
                                <td>${result.results.search_extractor.count || 0}</td>
                                <td><small>${result.results.search_extractor.batch_id || 'N/A'}</small></td>
                            </tr>
                            <tr>
                                <td><i class="bi bi-shop me-1 text-info"></i>GMB</td>
                                <td><span class="badge bg-${result.results.gmb_extractor.status === 'started' ? 'success' : 'danger'}">${result.results.gmb_extractor.status}</span></td>
                                <td>${result.results.gmb_extractor.count || 0}</td>
                                <td><small>${result.results.gmb_extractor.bulk_job_id || 'N/A'}</small></td>
                            </tr>
                            <tr>
                                <td><i class="bi bi-buildings me-1 text-warning"></i>Company</td>
                                <td><span class="badge bg-${result.results.company_extractor.status === 'started' ? 'success' : 'danger'}">${result.results.company_extractor.status}</span></td>
                                <td>${result.results.company_extractor.count || 0}</td>
                                <td><small>${result.results.company_extractor.job_id || 'N/A'}</small></td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
            
            <div class="alert alert-info mt-3">
                <i class="bi bi-info-circle me-2"></i>
                <strong>Total Processing:</strong> 
                ${result.summary.search_keywords} search keywords, 
                ${result.summary.gmb_queries} GMB queries, 
                ${result.summary.company_names} companies
            </div>

            <div class="mt-3">
                <a href="/combined/" class="btn btn-primary me-2">
                    <i class="bi bi-speedometer2 me-1"></i> View Dashboard
                </a>
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
            </div>
        `;

        modalBody.innerHTML = content;
        modal.show();

        // Re-enable button
        document.getElementById('start-all-extractors-btn').disabled = false;
        document.getElementById('all-extractors-spinner').classList.add('d-none');
    }

});