document.addEventListener('DOMContentLoaded', function() {
    const batchId = document.getElementById('company-batch-id-display').textContent.replace('ID: ', '');
    
    // Initialize batch detail
    fetchCompanyBatchDetail(batchId);
    fetchCompanyBatchJobs(batchId);

    // Auto refresh every 5 seconds
    setInterval(() => {
        fetchCompanyBatchDetail(batchId);
        fetchCompanyBatchJobs(batchId);
    }, 5000);

    // Function to fetch batch detail
    function fetchCompanyBatchDetail(batchId) {
        fetch(`/company/api/bulk/status/${batchId}/`)
            .then(response => response.json())
            .then(data => {
                updateBatchSummary(data);
            })
            .catch(error => {
                console.error('Error fetching batch detail:', error);
            });
    }

    // Function to fetch batch jobs
    function fetchCompanyBatchJobs(batchId) {
        const loadingSpinner = document.getElementById('company-loading-spinner');
        const jobListContainer = document.getElementById('company-job-list-container');
        
        if (!loadingSpinner || !jobListContainer) {
            console.error('Required DOM elements not found');
            return;
        }

        fetch(`/company/api/bulk/status/${batchId}/`)
            .then(response => response.json())
            .then(data => {
                loadingSpinner.style.display = 'none';
                jobListContainer.style.display = 'block';
                renderCompanyJobs(data.searches || []);
            })
            .catch(error => {
                console.error('Error fetching batch jobs:', error);
                if (loadingSpinner) {
                    loadingSpinner.innerHTML = '<p class="text-danger">Error loading jobs</p>';
                }
            });
    }

    // Function to update batch summary
    function updateBatchSummary(batchData) {
        // Update batch status
        const statusElement = document.getElementById('company-batch-aggregate-status');
        if (statusElement) {
            statusElement.textContent = batchData.status || 'Unknown';
            statusElement.className = `badge bg-${getStatusBadgeClass(batchData.status)}`;
        }

        // Update progress
        const progressElement = document.getElementById('company-batch-progress');
        if (progressElement) {
            const totalJobs = batchData.searches ? batchData.searches.length : 0;
            const completedJobs = batchData.searches ? batchData.searches.filter(job => job.status === 'completed').length : 0;
            const progress = totalJobs > 0 ? Math.round((completedJobs / totalJobs) * 100) : 0;
            
            progressElement.textContent = `${progress}%`;
            progressElement.style.width = `${progress}%`;
        }

        // Update counts
        const totalElement = document.getElementById('company-batch-total-companies');
        const completedElement = document.getElementById('company-batch-completed-companies');
        
        if (totalElement && completedElement) {
            const totalJobs = batchData.searches ? batchData.searches.length : 0;
            const completedJobs = batchData.searches ? batchData.searches.filter(job => job.bulk_search_job_status === 'completed').length : 0;
            
            totalElement.textContent = totalJobs;
            completedElement.textContent = completedJobs;
        }
        
        // Enable export button if batch is completed
        const exportLink = document.getElementById('export-company-batch-csv-link');
        if (exportLink) {
            if (batchData.bulk_search_job_status === 'completed' || batchData.bulk_search_job_status === 'done') {
                exportLink.classList.remove('disabled');
                exportLink.href = `/bulk/download/csv/${batchId}/`;
            } else {
                exportLink.classList.add('disabled');
                exportLink.href = '#';
            }
        }

        // Update Excel export button
        const exportExcelLink = document.getElementById('export-company-batch-excel-link');
        if (exportExcelLink) {
            if (batchData.bulk_search_job_status === 'completed' || batchData.bulk_search_job_status === 'done') {
                exportExcelLink.classList.remove('disabled');
                exportExcelLink.href = `/bulk/download/xlsx/${batchId}/`;
            } else {
                exportExcelLink.classList.add('disabled');
                exportExcelLink.href = '#';
            }
        }
    }

    // Function to render company jobs
    function renderCompanyJobs(jobs) {
        const tbody = document.getElementById('company-job-list-tbody');
        if (!tbody) {
            console.error('Job list tbody not found');
            return;
        }
        
        if (jobs.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">No jobs found in this batch</td></tr>';
            return;
        }

        let jobsHTML = '';
        jobs.forEach(job => {
            jobsHTML += `
                <tr>
                    <td>${job.company_name || job.keyword || 'N/A'}</td>
                    <td>
                        <span class="badge bg-${getStatusBadgeClass(job.status)}">
                            ${job.status || 'unknown'}
                        </span>
                    </td>
                    <td>${job.details_found || job.results_count || 0}</td>
                    <td>
                        ${(job.status === 'completed' || job.status === 'done') ? 
                            `<a href="/result/${job.id}/" class="btn btn-sm btn-outline-primary">
                                <i class="bi bi-eye me-1"></i> View Results
                            </a>` : 
                            '<span class="text-muted">Pending</span>'
                        }
                    </td>
                </tr>
            `;
        });

        tbody.innerHTML = jobsHTML;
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

    // Add refresh button functionality
    const refreshButton = document.getElementById('refresh-batch-detail');
    if (refreshButton) {
        refreshButton.addEventListener('click', function() {
            const spinner = this.querySelector('.spinner-border');
            spinner.classList.remove('d-none');
            
            fetchCompanyBatchDetail(batchId);
            fetchCompanyBatchJobs(batchId);
            
            setTimeout(() => {
                spinner.classList.add('d-none');
            }, 1000);
        });
    }
});