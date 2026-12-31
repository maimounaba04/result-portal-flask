// Validation script for HTML structure and responsive design
document.addEventListener('DOMContentLoaded', function() {
    // Log validation start
    console.log('Starting template validation...');
    
    // Check for proper HTML structure
    function validateHTMLStructure() {
        // Check for required elements
        const hasDoctype = document.doctype !== null;
        const hasHtmlTag = document.querySelector('html') !== null;
        const hasHeadTag = document.querySelector('head') !== null;
        const hasBodyTag = document.querySelector('body') !== null;
        const hasTitle = document.querySelector('title') !== null;
        
        // Check for responsive meta tag
        const hasViewportMeta = document.querySelector('meta[name="viewport"]') !== null;
        
        // Check for proper nesting
        const bodyChildren = document.body.children;
        let properNesting = true;
        for (let i = 0; i < bodyChildren.length; i++) {
            if (bodyChildren[i].tagName === 'HEAD' || bodyChildren[i].tagName === 'HTML') {
                properNesting = false;
                break;
            }
        }
        
        // Return validation results
        return {
            hasDoctype,
            hasHtmlTag,
            hasHeadTag,
            hasBodyTag,
            hasTitle,
            hasViewportMeta,
            properNesting,
            isValid: hasDoctype && hasHtmlTag && hasHeadTag && hasBodyTag && hasTitle && hasViewportMeta && properNesting
        };
    }
    
    // Check for responsive design
    function validateResponsiveDesign() {
        // Check for responsive CSS
        const styleSheets = document.styleSheets;
        let hasMediaQueries = false;
        
        for (let i = 0; i < styleSheets.length; i++) {
            try {
                const rules = styleSheets[i].cssRules || styleSheets[i].rules;
                for (let j = 0; j < rules.length; j++) {
                    if (rules[j].type === CSSRule.MEDIA_RULE) {
                        hasMediaQueries = true;
                        break;
                    }
                }
                if (hasMediaQueries) break;
            } catch (e) {
                // Security error for cross-origin stylesheets
                console.log('Could not access stylesheet rules');
            }
        }
        
        // Check for responsive elements
        const hasFlexbox = document.querySelectorAll('.d-flex, [class*="flex-"]').length > 0;
        const hasGrid = document.querySelectorAll('.row, .col, [class*="col-"]').length > 0;
        const hasResponsiveImages = document.querySelectorAll('img[class*="img-fluid"]').length > 0;
        
        // Return validation results
        return {
            hasMediaQueries,
            hasFlexbox,
            hasGrid,
            hasResponsiveImages,
            isValid: hasMediaQueries && (hasFlexbox || hasGrid)
        };
    }
    
    // Run validations
    const htmlValidation = validateHTMLStructure();
    const responsiveValidation = validateResponsiveDesign();
    
    // Log validation results
    console.log('HTML Structure Validation:', htmlValidation);
    console.log('Responsive Design Validation:', responsiveValidation);
    
    // Overall validation status
    const isValid = htmlValidation.isValid && responsiveValidation.isValid;
    console.log('Overall Validation:', isValid ? 'PASSED' : 'FAILED');
    
    // Add validation results to page if in debug mode
    if (window.location.search.includes('debug=true')) {
        const validationContainer = document.createElement('div');
        validationContainer.className = 'validation-container';
        validationContainer.innerHTML = `
            <h3>Template Validation Results</h3>
            <h4>HTML Structure: <span class="${htmlValidation.isValid ? 'validation-success' : 'validation-error'}">${htmlValidation.isValid ? 'PASSED' : 'FAILED'}</span></h4>
            <ul>
                <li>Doctype: ${htmlValidation.hasDoctype ? '✓' : '✗'}</li>
                <li>HTML Tag: ${htmlValidation.hasHtmlTag ? '✓' : '✗'}</li>
                <li>Head Tag: ${htmlValidation.hasHeadTag ? '✓' : '✗'}</li>
                <li>Body Tag: ${htmlValidation.hasBodyTag ? '✓' : '✗'}</li>
                <li>Title: ${htmlValidation.hasTitle ? '✓' : '✗'}</li>
                <li>Viewport Meta: ${htmlValidation.hasViewportMeta ? '✓' : '✗'}</li>
                <li>Proper Nesting: ${htmlValidation.properNesting ? '✓' : '✗'}</li>
            </ul>
            
            <h4>Responsive Design: <span class="${responsiveValidation.isValid ? 'validation-success' : 'validation-error'}">${responsiveValidation.isValid ? 'PASSED' : 'FAILED'}</span></h4>
            <ul>
                <li>Media Queries: ${responsiveValidation.hasMediaQueries ? '✓' : '✗'}</li>
                <li>Flexbox: ${responsiveValidation.hasFlexbox ? '✓' : '✗'}</li>
                <li>Grid: ${responsiveValidation.hasGrid ? '✓' : '✗'}</li>
                <li>Responsive Images: ${responsiveValidation.hasResponsiveImages ? '✓' : '✗'}</li>
            </ul>
            
            <h4>Overall: <span class="${isValid ? 'validation-success' : 'validation-error'}">${isValid ? 'PASSED' : 'FAILED'}</span></h4>
        `;
        
        document.body.prepend(validationContainer);
    }
});
