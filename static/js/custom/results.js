document.addEventListener('DOMContentLoaded', function () {
    const accordionContainer = document.getElementById('company-results-accordion-container');
    const loadingIndicator = document.getElementById('company-loading-indicator');

    // Function to fetch company search batches
    function fetchCompanyBatches() {
        console.log("Fetching company batches...");

        fetch('/company/api/bulk/status/all/')
            .then(response => {
                console.log("Response status:", response.status);
                if (!response.ok) {
                    throw new Error('Network response was not ok');
                }
                return response.json();
            })
            .then(data => {
                console.log("API Response:", data);
                console.log("Batches found:", data.batches ? data.batches.length : 0);

                loadingIndicator.style.display = 'none';
                renderCompanyBatches(data.batches || data || []);
            })
            .catch(error => {
                console.error('Error fetching company batches:', error);
                loadingIndicator.innerHTML = `
                    <div class="alert alert-danger">
                        <i class="bi bi-exclamation-triangle"></i>
                        Error loading company search history. Please try again.
                    </div>
                `;
            });
    }

    // Function to render company batches as accordion items
    function renderCompanyBatches(batches) {
        console.log("Rendering batches:", batches);


        if (batches.length === 0) {
            accordionContainer.innerHTML = `
                <div class="text-center p-5">
                    <i class="bi bi-buildings fs-1 text-muted mb-3"></i>
                    <h5 class="text-muted">No company search jobs found.</h5>
                    <p class="text-muted">Get started by creating a <a href="/search/">new search</a>.</p>
                </div>
            `;
            return;
        }

        let accordionHTML = '';
        batches.forEach((batch, index) => {
            const uniqueId = `batch-index-${index}`;
            const batchId = batch.id || batch.job_pk;
            const createdDate = new Date(batch.created_at || batch.started_at).toLocaleString();
            const status = batch.status || 'unknown';
            const progress = batch.progress || 0;
            const totalJobs = batch.total_searches || batch.total_keywords || 0;
            const completedJobs = batch.completed_searches || batch.completed_keywords || 0;
            const batchType = batch.type || 'bulk';

            if (batchType === 'single') {
                accordionHTML += createSingleSearchCard(batch, uniqueId, batchId, createdDate, status);
            } else {
                accordionHTML += createBulkSearchCard(batch, batchId, createdDate, status, progress, totalJobs, completedJobs);
            }
        });


        accordionContainer.innerHTML = accordionHTML;

    

        // Load jobs for bulk searches when accordion is opened
        document.querySelectorAll('.accordion-button').forEach(button => {
            button.addEventListener('click', function () {
                const target = this.getAttribute('data-bs-target');
                const batchId = target.replace('#company-collapse-', '');
                const jobsContainer = document.getElementById(`company-jobs-${batchId}`);

                // Only load if not already loaded and it's a bulk search
                if (jobsContainer && jobsContainer.querySelector('.spinner-border')) {
                    loadCompanyBatchJobs(batchId, jobsContainer);
                }
            });
        });
    }

    function createSingleSearchCard(batch, uniqueId, batchId, createdDate, status) {
        const companyName = batch.company_name || 'Unknown Company';

        return `
        <div class="accordion-item border-bottom">
            <h2 class="accordion-header" id="company-heading-${uniqueId}">
                <button class="accordion-button collapsed py-3" type="button" data-bs-toggle="collapse" 
                        data-bs-target="#company-collapse-${uniqueId}" aria-expanded="false" 
                        aria-controls="company-collapse-${uniqueId}">
                    <div class="d-flex justify-content-between align-items-center w-100 me-3">
                        <div class="d-flex align-items-center">
                            <i class="bi bi-building me-3 text-primary"></i>
                            <div class="text-start">
                                <div class="fw-bold fs-6">${companyName}</div>
                                <small class="text-muted">
                                    <i class="bi bi-clock me-1"></i>${createdDate}
                                    <span class="badge bg-info ms-2">Single Search</span>
                                </small>
                            </div>
                        </div>
                        <div class="d-flex align-items-center">
                            <span class="badge bg-${getStatusBadgeClass(status)} me-2">${status.toUpperCase()}</span>
                        </div>
                    </div>
                </button>
            </h2>
            <div id="company-collapse-${uniqueId}" class="accordion-collapse collapse" 
                 aria-labelledby="company-heading-${uniqueId}" data-bs-parent="#company-results-accordion-container">
                <div class="accordion-body bg-light text-center">
                    <a href="/result/${batchId}/" class="btn btn-primary">
                        <i class="bi bi-building me-1"></i> View Company Details
                    </a>
                    ${status === 'completed' || status === 'done' ?
                `<a href="/result/download/csv/${batchId}/" class="btn btn-success ms-2">
                            <i class="bi bi-download me-1"></i> Download CSV
                        </a>` : ''
            }
                </div>
            </div>
        </div>
    `;
    }


    function createBulkSearchCard(batch, batchId, createdDate, status, progress, totalJobs, completedJobs) {
        return `
            <div class="accordion-item border-bottom">
                <h2 class="accordion-header" id="company-heading-${batchId}">
                    <button class="accordion-button collapsed py-3" type="button" data-bs-toggle="collapse" 
                            data-bs-target="#company-collapse-${batchId}" aria-expanded="false" 
                            aria-controls="company-collapse-${batchId}">
                        <div class="d-flex justify-content-between align-items-center w-100 me-3">
                            <div class="d-flex align-items-center">
                                <i class="bi bi-collection me-3 text-primary"></i>
                                <div class="text-start">
                                    <div class="fw-bold fs-6">Bulk Search #${batchId}</div>
                                    <small class="text-muted">
                                        <i class="bi bi-clock me-1"></i>${createdDate}
                                        <span class="badge bg-secondary ms-2">${totalJobs} companies</span>
                                    </small>
                                </div>
                            </div>
                            <div class="d-flex align-items-center">
                                <span class="badge bg-${getStatusBadgeClass(status)} me-2">${status.toUpperCase()}</span>
                                <span class="badge bg-light text-dark border me-2">${completedJobs}/${totalJobs}</span>
                            </div>
                        </div>
                    </button>
                </h2>
                <div id="company-collapse-${batchId}" class="accordion-collapse collapse" 
                     aria-labelledby="company-heading-${batchId}" data-bs-parent="#company-results-accordion-container">
                    <div class="accordion-body bg-light">
                        <div class="row mb-3">
                            <div class="col-md-6">
                                <h6 class="fw-bold">Batch Information</h6>
                                <div class="mb-2">
                                    <strong>Status:</strong> 
                                    <span class="text-capitalize badge bg-${getStatusBadgeClass(status)} ms-2">${status}</span>
                                </div>
                                <div class="mb-2">
                                    <strong>Progress:</strong> ${progress}%
                                </div>
                                <div class="mb-2">
                                    <strong>Companies:</strong> ${completedJobs} of ${totalJobs} completed
                                </div>
                            </div>
                            <div class="col-md-6 text-end">
                                <a href="/bulk/status/${batchId}/" class="btn btn-primary btn-sm">
                                    <i class="bi bi-eye me-1"></i> View Details
                                </a>
                                ${(status === 'completed' || status === 'done') ?
                `<a href="/bulk/download/csv/${batchId}/" class="btn btn-success btn-sm ms-1">
                                        <i class="bi bi-download me-1"></i> Export CSV
                                    </a>
                                    <a href="/bulk/download/xlsx/${batchId}/" class="btn btn-success btn-sm ms-1">
                                        <i class="bi bi-file-excel me-1"></i> Export Excel
                                    </a>` : ''
            }
                            </div>
                        </div>
                        
                        <!-- Progress Bar -->
                        <div class="progress mb-3" style="height: 6px;">
                            <div class="progress-bar bg-success" role="progressbar" 
                                 style="width: ${progress}%" aria-valuenow="${progress}" 
                                 aria-valuemin="0" aria-valuemax="100"></div>
                        </div>

                        <!-- Jobs List -->
                        <div id="company-jobs-${batchId}">
                            <div class="text-center py-2">
                                <div class="spinner-border spinner-border-sm text-primary" role="status"></div>
                                <span class="ms-2 text-muted">Loading companies...</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    // Function to load jobs for a specific bulk batch
    function loadCompanyBatchJobs(batchId, container) {
        fetch(`/company/api/bulk/status/${batchId}/`)
            .then(response => response.json())
            .then(data => {
                console.log("Batch jobs data:", data);
                const jobs = data.searches || [];
                let jobsHTML = '';

                if (jobs.length === 0) {
                    jobsHTML = '<p class="text-muted">No companies found in this batch.</p>';
                } else {
                    jobsHTML = `
                        <h6 class="fw-bold mb-3">Companies in this Batch</h6>
                        <div class="table-responsive">
                            <table class="table table-sm table-hover">
                                <thead class="table-light">
                                    <tr>
                                        <th>Company Name</th>
                                        <th>Status</th>
                                        <th>Results</th>
                                        <th>Actions</th>
                                    </tr>
                                </thead>
                                <tbody>
                    `;

                    jobs.forEach(job => {
                        jobsHTML += `
                            <tr>
                                <td>${job.keyword || job.company_name || 'N/A'}</td>
                                <td><span class="badge bg-${getStatusBadgeClass(job.status)}">${job.status}</span></td>
                                <td>${job.results_count || job.details_found || 0} results</td>
                                <td>
                                    ${(job.status === 'completed' || job.status === 'done') ?
                                `<a href="/result/${job.id}/" class="btn btn-outline-primary btn-sm">
                                            <i class="bi bi-eye"></i> View
                                        </a>` :
                                '<span class="text-muted">Pending</span>'
                            }
                                </td>
                            </tr>
                        `;
                    });

                    jobsHTML += `</tbody></table></div>`;
                }

                container.innerHTML = jobsHTML;
            })
            .catch(error => {
                console.error('Error loading batch jobs:', error);
                container.innerHTML = '<p class="text-danger">Error loading companies</p>';
            });
    }

    // Function to get badge class based on status
    function getStatusBadgeClass(status) {
        if (!status) return 'secondary';

        switch (status.toLowerCase()) {
            case 'completed':
            case 'done':
                return 'success';
            case 'running':
            case 'processing':
                return 'primary';
            case 'pending':
                return 'warning';
            case 'failed':
                return 'danger';
            default:
                return 'secondary';
        }
    }

    // Auto-refresh every 10 seconds
    // setInterval(fetchCompanyBatches, 10000);

    // Initialize
    fetchCompanyBatches();
});