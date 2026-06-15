document.addEventListener('DOMContentLoaded', () => {
    // 1. Auto-dismiss alerts after 4 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            if (bsAlert) {
                bsAlert.close();
            }
        }, 4000);
    });

    // 2. Validate PDF format on file input change
    const fileInput = document.querySelector('input[type="file"][name="resume"]');
    if (fileInput) {
        fileInput.addEventListener('change', (e) => {
            const file = e.target.files[0];
            if (file) {
                const extension = file.name.split('.').pop().toLowerCase();
                const feedbackEl = document.getElementById('file-feedback');
                
                if (extension !== 'pdf') {
                    // Invalid file
                    fileInput.value = ''; // Clear selection
                    if (feedbackEl) {
                        feedbackEl.textContent = 'Only PDF format is allowed!';
                        feedbackEl.className = 'text-danger mt-1 d-block';
                    }
                    e.target.classList.add('is-invalid');
                } else if (file.size > 5 * 1024 * 1024) {
                    // Over 5MB
                    fileInput.value = '';
                    if (feedbackEl) {
                        feedbackEl.textContent = 'File size must be less than 5 MB.';
                        feedbackEl.className = 'text-danger mt-1 d-block';
                    }
                    e.target.classList.add('is-invalid');
                } else {
                    // Valid file
                    if (feedbackEl) {
                        feedbackEl.textContent = 'Valid PDF selected!';
                        feedbackEl.className = 'text-success mt-1 d-block';
                    }
                    e.target.classList.remove('is-invalid');
                    e.target.classList.add('is-valid');
                }
            }
        });
    }

    // 3. Highlight current active menu links based on location
    const currentPath = window.location.pathname;
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        const href = link.getAttribute('href');
        if (href && currentPath === href) {
            link.classList.add('active', 'fw-bold');
            link.style.borderBottom = '2px solid #6366f1';
        }
    });
});
