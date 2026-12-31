// Dropdown Fix - Preventing Dropdowns from Closing Too Quickly

document.addEventListener('DOMContentLoaded', function() {
    // Fix for dropdown menus closing too quickly
    const dropdownMenus = document.querySelectorAll('.dropdown-menu');
    const dropdownToggles = document.querySelectorAll('.dropdown-toggle');
    
    // Prevent mouseout events from immediately closing dropdowns
    dropdownMenus.forEach(menu => {
        // Prevent the dropdown from closing when mouse leaves the toggle button
        menu.addEventListener('mouseleave', function(e) {
            // Add a small delay before closing
            setTimeout(() => {
                // Only close if we're not hovering on the menu or its parent toggle
                if (!menu.matches(':hover') && 
                    !menu.previousElementSibling.matches(':hover')) {
                    let bsDropdown = bootstrap.Dropdown.getInstance(menu.previousElementSibling);
                    if (bsDropdown) {
                        bsDropdown.hide();
                    }
                }
            }, 300); // 300ms delay gives you time to move mouse to menu
        });
    });
    
    // Make dropdowns stay open on hover
    dropdownToggles.forEach(toggle => {
        toggle.addEventListener('mouseover', function(e) {
            let bsDropdown = bootstrap.Dropdown.getInstance(this);
            if (!bsDropdown) {
                bsDropdown = new bootstrap.Dropdown(this);
            }
            bsDropdown.show();
        });
    });
    
    // Ensure touch devices work properly by maintaining click behavior
    dropdownToggles.forEach(toggle => {
        toggle.addEventListener('click', function(e) {
            e.stopPropagation(); // Prevent event bubbling
            
            // Toggle dropdown on click
            let bsDropdown = bootstrap.Dropdown.getInstance(this);
            if (!bsDropdown) {
                bsDropdown = new bootstrap.Dropdown(this);
                bsDropdown.show();
            } else {
                if (this.getAttribute('aria-expanded') === 'true') {
                    bsDropdown.hide();
                } else {
                    bsDropdown.show();
                }
            }
        });
    });
    
    // Make dropdown items require a deliberate click
    const dropdownItems = document.querySelectorAll('.dropdown-item');
    dropdownItems.forEach(item => {
        item.addEventListener('click', function(e) {
            // Only prevent default if it's a parent menu item with children
            if (this.nextElementSibling && 
                this.nextElementSibling.classList.contains('dropdown-menu')) {
                e.preventDefault();
            }
        });
    });
});