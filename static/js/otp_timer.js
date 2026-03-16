// static/js/otp_timer.js

/**
 * Starts a countdown timer displayed in a DOM element.
 * Used for OTP expiry countdown.
 * 
 * elementId: The HTML element id where countdown shows
 * durationSeconds: How many seconds to count down from
 */
function startOTPCountdown(elementId, durationSeconds) {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    let remaining = durationSeconds;
    
    const interval = setInterval(() => {
        const minutes = Math.floor(remaining / 60);
        const seconds = remaining % 60;
        
        // Format as MM:SS (e.g., "04:32")
        element.textContent = 
            String(minutes).padStart(2, '0') + ':' + 
            String(seconds).padStart(2, '0');
        
        if (remaining <= 60) {
            element.style.color = '#ff4444'; // Red when less than 1 minute
        }
        
        if (remaining <= 0) {
            clearInterval(interval);
            element.textContent = 'EXPIRED';
            element.style.color = '#ff4444';
        }
        
        remaining--;
    }, 1000);
    
    return interval; // Return so caller can cancel if needed
}

/**
 * Session countdown timer — shown on payment pages
 * Calls /api/session-status every 5 seconds to get real remaining time
 */
function startSessionTimer(elementId) {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    async function updateTimer() {
        try {
            const response = await fetch('/api/session-status');
            const data = await response.json();
            
            if (!data.active) {
                element.textContent = 'SESSION EXPIRED';
                element.style.color = '#ff4444';
                // Redirect to login after 2 seconds
                setTimeout(() => { window.location.href = '/login'; }, 2000);
                return;
            }
            
            const seconds = data.time_remaining_seconds;
            const minutes = Math.floor(seconds / 60);
            const secs = seconds % 60;
            element.textContent = 
                `${String(minutes).padStart(2,'0')}m ${String(secs).padStart(2,'0')}s`;
            
            // Color coding based on time remaining
            if (seconds < 120) {
                element.style.color = '#ff4444'; // Red under 2 minutes
            } else if (seconds < 300) {
                element.style.color = '#ffaa00'; // Yellow under 5 minutes
            } else {
                element.style.color = '#00ff88'; // Green otherwise
            }
            
        } catch (error) {
            console.error('Session timer error:', error);
        }
    }
    
    updateTimer(); // Run immediately
    return setInterval(updateTimer, 5000); // Then every 5 seconds
}