// UniFi Presence - Shared Utilities
function showNotification(message, type) {
    var toast = $('<div class="toast-notification toast-' + type + '">' + message + '</div>');
    $('body').append(toast);
    toast.fadeIn();
    setTimeout(function() { toast.fadeOut(function() { toast.remove(); }); }, 3000);
}

function validateMac(mac) {
    return /^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$/.test(mac);
}

function timeAgo(timestamp) {
    var seconds = Math.floor(Date.now() / 1000) - timestamp;
    if (seconds < 60) return seconds + ' sec ago';
    if (seconds < 3600) return Math.floor(seconds / 60) + ' min ago';
    if (seconds < 86400) return Math.floor(seconds / 3600) + ' hr ago';
    return Math.floor(seconds / 86400) + ' days ago';
}
