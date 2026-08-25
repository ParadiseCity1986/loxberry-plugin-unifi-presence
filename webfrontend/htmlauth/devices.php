<?php
require_once "loxberry_system.php";
require_once "loxberry_web.php";

$L = LBSystem::readlanguage("language.ini");
$template_title = "UniFi Presence - " . ($L['NAV.DEVICES'] ?? 'Devices');
$helplink = "https://wiki.loxberry.de/plugins/unifi_presence/start";
$helptemplate = "help.html";

LBWeb::lbheader($template_title, $helplink, $helptemplate);
?>

<link rel="stylesheet" href="css/style.css">
<script src="js/script.js"></script>

<div data-role="navbar">
    <ul>
        <li><a href="index.php"><?= $L['NAV.SETTINGS'] ?? 'Settings' ?></a></li>
        <li><a href="devices.php" class="ui-btn-active"><?= $L['NAV.DEVICES'] ?? 'Devices' ?></a></li>
        <li><a href="status.php"><?= $L['NAV.STATUS'] ?? 'Status' ?></a></li>
    </ul>
</div>

<h3><?= $L['DEVICES.DISCOVERY'] ?? 'Device Discovery' ?></h3>
<div style="margin-bottom: 12px;">
    <button type="button" id="btn-scan" class="ui-btn ui-corner-all ui-btn-b ui-btn-inline"><?= $L['DEVICES.SCAN'] ?? 'Scan Controller' ?></button>
    <span id="scan-status" style="margin-left: 10px; font-weight: bold;"></span>
</div>

<!-- Discovery Controls / Filter Bar -->
<div id="discovery-controls" style="display:none;" class="filter-bar">
    <div class="filter-group">
        <label for="filter-search">🔍</label>
        <input type="text" id="filter-search" class="filter-input" style="width: 220px;" placeholder="<?= $L['DEVICES.SEARCH_PLACEHOLDER'] ?? 'Search (MAC, Name, IP)...' ?>">
    </div>
    
    <div class="filter-group">
        <label for="filter-status"><?= $L['DEVICES.STATUS'] ?? 'Status' ?>:</label>
        <select id="filter-status" class="filter-input" data-mini="true">
            <option value="all"><?= $L['DEVICES.FILTER_ALL'] ?? 'Show All' ?></option>
            <option value="online"><?= $L['DEVICES.FILTER_ONLINE'] ?? 'Online Only' ?></option>
            <option value="offline"><?= $L['DEVICES.FILTER_OFFLINE'] ?? 'Offline Only' ?></option>
        </select>
    </div>
    
    <div class="filter-group" style="margin-left: auto;">
        <span id="discovery-count" class="count-badge">0 Geräte</span>
    </div>
</div>

<table id="table-discovery" class="device-table" style="display:none;">
    <thead>
        <tr>
            <th style="width: 40px;"><input type="checkbox" id="check-all-discovery"></th>
            <th class="sortable-th" data-col="status"><?= $L['DEVICES.STATUS'] ?? 'Status' ?> <span class="sort-icon">↕</span></th>
            <th class="sortable-th" data-col="mac"><?= $L['DEVICES.MAC'] ?? 'MAC' ?> <span class="sort-icon">↕</span></th>
            <th class="sortable-th" data-col="name"><?= $L['DEVICES.NAME'] ?? 'Name/Hostname' ?> <span class="sort-icon">↕</span></th>
            <th class="sortable-th" data-col="ip"><?= $L['DEVICES.IP'] ?? 'IP' ?> <span class="sort-icon">↕</span></th>
            <th class="sortable-th" data-col="type"><?= $L['DEVICES.TYPE'] ?? 'Type' ?> <span class="sort-icon">↕</span></th>
        </tr>
    </thead>
    <tbody></tbody>
</table>

<div id="discovery-actions" style="display:none; margin-top: 10px;">
    <button type="button" id="btn-add-selected" class="ui-btn ui-corner-all ui-btn-b ui-btn-inline"><?= $L['DEVICES.ADD_SELECTED'] ?? 'Add Selected' ?></button>
</div>

<hr>

<h3><?= $L['DEVICES.MANUAL'] ?? 'Manual Device Entry' ?></h3>
<form data-ajax="false" id="form-manual-add">
    <div class="ui-field-contain">
        <label for="manual_mac"><?= $L['DEVICES.MAC'] ?? 'MAC Address' ?></label>
        <input type="text" id="manual_mac" placeholder="aa:bb:cc:dd:ee:ff">
    </div>
    <div class="ui-field-contain">
        <label for="manual_alias"><?= $L['DEVICES.ALIAS'] ?? 'Alias' ?></label>
        <input type="text" id="manual_alias" placeholder="My Device">
    </div>
    <button type="submit" class="ui-btn ui-corner-all ui-btn-inline"><?= $L['DEVICES.ADD'] ?? 'Add Device' ?></button>
</form>

<hr>

<h3><?= $L['DEVICES.TRACKED'] ?? 'Tracked Devices (Watchlist)' ?></h3>
<table id="table-tracked" class="device-table">
    <thead>
        <tr>
            <th><?= $L['DEVICES.ALIAS'] ?? 'Alias' ?></th>
            <th><?= $L['DEVICES.MAC'] ?? 'MAC' ?></th>
            <th style="width: 100px; text-align: center;"><?= $L['DEVICES.ENABLED'] ?? 'Enabled' ?></th>
            <th style="width: 100px; text-align: center;"><?= $L['DEVICES.ACTIONS'] ?? 'Actions' ?></th>
        </tr>
    </thead>
    <tbody></tbody>
</table>

<div style="margin-top: 15px;">
    <button type="button" id="btn-save-watchlist" class="ui-btn ui-corner-all ui-btn-b ui-btn-inline"><?= $L['DEVICES.SAVE_WATCHLIST'] ?? 'Save Watchlist' ?></button>
    <span id="save-watchlist-status" style="margin-left: 10px; font-weight: bold;"></span>
</div>

<script>
let trackedDevices = [];
let discoveredDevices = [];
let sortCol = 'status';
let sortAsc = false; // default: online first

$(document).ready(function() {
    loadTrackedDevices();

    $('#btn-scan').click(function() {
        $('#scan-status').text('Scanning Controller...').css('color', 'black');
        $('#table-discovery').hide();
        $('#discovery-controls').hide();
        $('#discovery-actions').hide();
        
        $.get('ajax.php', { action: 'discover_devices' }, function(res) {
            if (res.success && Array.isArray(res.data)) {
                discoveredDevices = res.data;
                $('#scan-status').text('Found ' + discoveredDevices.length + ' devices.').css('color', 'green');
                $('#discovery-controls').show();
                $('#table-discovery').show();
                $('#discovery-actions').show();
                renderDiscoveryTable();
            } else {
                $('#scan-status').text('Error: ' + (res.message || 'Discovery failed')).css('color', 'red');
            }
        }).fail(function() {
            $('#scan-status').text('Failed to connect to backend.').css('color', 'red');
        });
    });

    // Search filter live typing
    $('#filter-search').on('input keyup', function() {
        renderDiscoveryTable();
    });

    // Status filter change
    $('#filter-status').on('change', function() {
        renderDiscoveryTable();
    });

    // Column Header Sorting
    $('.sortable-th').click(function() {
        let col = $(this).data('col');
        if (sortCol === col) {
            sortAsc = !sortAsc;
        } else {
            sortCol = col;
            sortAsc = true;
        }
        
        $('.sortable-th').removeClass('sorted-asc sorted-desc');
        $('.sortable-th .sort-icon').text('↕');
        
        if (sortAsc) {
            $(this).addClass('sorted-asc').find('.sort-icon').text('▲');
        } else {
            $(this).addClass('sorted-desc').find('.sort-icon').text('▼');
        }
        
        renderDiscoveryTable();
    });

    // Check All visible
    $('#check-all-discovery').change(function() {
        $('.chk-discover').prop('checked', $(this).prop('checked'));
    });

    // Add Selected button
    $('#btn-add-selected').click(function() {
        let count = 0;
        $('.chk-discover:checked').each(function() {
            let mac = $(this).data('mac');
            let alias = $(this).data('alias') || mac;
            addDeviceToTable(mac, alias, true);
            count++;
        });
        if (count > 0) {
            saveDevices();
            showNotification(count + ' Gerät(e) zur Watchlist hinzugefügt', 'success');
        }
    });

    // Manual Add Form
    $('#form-manual-add').submit(function(e) {
        e.preventDefault();
        let mac = $('#manual_mac').val().trim();
        let alias = $('#manual_alias').val().trim();
        if (mac && alias) {
            addDeviceToTable(mac, alias, true);
            saveDevices();
            $('#manual_mac').val('');
            $('#manual_alias').val('');
            showNotification('Gerät hinzugefügt', 'success');
        }
    });

    $('#btn-save-watchlist').click(function() {
        saveDevices();
    });
});

function renderDiscoveryTable() {
    let searchTerm = ($('#filter-search').val() || '').toLowerCase().trim();
    let statusFilter = $('#filter-status').val() || 'all';
    
    // Filter
    let filtered = discoveredDevices.filter(function(dev) {
        // Status filter
        if (statusFilter === 'online' && !dev.is_online) return false;
        if (statusFilter === 'offline' && dev.is_online) return false;
        
        // Search filter (MAC, Name, Hostname, IP)
        if (searchTerm) {
            let mac = (dev.mac || '').toLowerCase();
            let name = (dev.name || '').toLowerCase();
            let host = (dev.hostname || '').toLowerCase();
            let ip = (dev.ip || '').toLowerCase();
            if (!mac.includes(searchTerm) && !name.includes(searchTerm) && !host.includes(searchTerm) && !ip.includes(searchTerm)) {
                return false;
            }
        }
        return true;
    });

    // Sort
    filtered.sort(function(a, b) {
        let valA, valB;
        if (sortCol === 'status') {
            valA = a.is_online ? 1 : 0;
            valB = b.is_online ? 1 : 0;
        } else if (sortCol === 'mac') {
            valA = (a.mac || '').toLowerCase();
            valB = (b.mac || '').toLowerCase();
        } else if (sortCol === 'name') {
            valA = (a.name || a.hostname || '').toLowerCase();
            valB = (b.name || b.hostname || '').toLowerCase();
        } else if (sortCol === 'ip') {
            // IP numeric comparison helper
            valA = (a.ip || '').split('.').map(n => n.padStart(3, '0')).join('.');
            valB = (b.ip || '').split('.').map(n => n.padStart(3, '0')).join('.');
        } else if (sortCol === 'type') {
            valA = (a.type || '').toLowerCase();
            valB = (b.type || '').toLowerCase();
        } else {
            valA = '';
            valB = '';
        }
        
        if (valA < valB) return sortAsc ? -1 : 1;
        if (valA > valB) return sortAsc ? 1 : -1;
        return 0;
    });

    // Update count badge
    $('#discovery-count').text(filtered.length + ' von ' + discoveredDevices.length + ' Geräten');

    // Render HTML
    let html = '';
    if (filtered.length === 0) {
        html = '<tr><td colspan="6" style="text-align: center; color: #888; padding: 20px;">Keine passenden Geräte gefunden.</td></tr>';
    } else {
        filtered.forEach(function(dev) {
            let statusBadge = dev.is_online 
                ? '<span class="badge-online">● Online</span>' 
                : '<span class="badge-offline">○ Offline</span>';
            let displayName = dev.name || dev.hostname || '-';
            let aliasPrefill = dev.name || dev.hostname || dev.mac;
            let displayIp = dev.ip || '-';
            let displayType = dev.type || 'WiFi';
            
            // Check if already in watchlist
            let isTracked = trackedDevices.some(d => (d.mac || '').toLowerCase() === (dev.mac || '').toLowerCase());
            let rowStyle = isTracked ? 'opacity: 0.65; background-color: #f0fdf4;' : '';
            let trackedBadge = isTracked ? ' <span style="font-size: 11px; color: #16a34a; font-weight: bold;">(In Watchlist)</span>' : '';

            html += `<tr style="${rowStyle}">
                <td><input type="checkbox" class="chk-discover" data-mac="${escapeHtml(dev.mac)}" data-alias="${escapeHtml(aliasPrefill)}"></td>
                <td>${statusBadge}</td>
                <td><span style="font-family: monospace;">${escapeHtml(dev.mac)}</span></td>
                <td><strong>${escapeHtml(displayName)}</strong>${trackedBadge}</td>
                <td>${escapeHtml(displayIp)}</td>
                <td>${escapeHtml(displayType)}</td>
            </tr>`;
        });
    }

    $('#table-discovery tbody').html(html);
    $('#check-all-discovery').prop('checked', false);
}

function loadTrackedDevices() {
    $.get('ajax.php', { action: 'get_config' }, function(res) {
        if (res.success && res.data && res.data.tracked_devices) {
            trackedDevices = res.data.tracked_devices;
            renderTrackedDevices();
        }
    });
}

function renderTrackedDevices() {
    let html = '';
    if (trackedDevices.length === 0) {
        html = '<tr><td colspan="4" style="text-align:center; color: #888; padding: 15px;">Noch keine Geräte in der Watchlist. Nutze die Gerätesuche oder manuelle Eingabe oben.</td></tr>';
    } else {
        trackedDevices.forEach(function(dev, idx) {
            html += `<tr data-idx="${idx}">
                <td><input type="text" class="edit-alias" style="padding: 4px 8px; width: 90%;" value="${escapeHtml(dev.alias)}"></td>
                <td style="font-family: monospace;">${escapeHtml(dev.mac)}</td>
                <td style="text-align: center;"><input type="checkbox" class="edit-enabled" ${dev.enabled ? 'checked' : ''}></td>
                <td style="text-align: center;"><button type="button" class="ui-btn ui-corner-all ui-btn-inline ui-mini btn-del-dev" style="color: red;">Löschen</button></td>
            </tr>`;
        });
    }
    $('#table-tracked tbody').html(html);

    $('.btn-del-dev').click(function() {
        let idx = $(this).closest('tr').data('idx');
        trackedDevices.splice(idx, 1);
        renderTrackedDevices();
    });
}

function addDeviceToTable(mac, alias, enabled) {
    let macNorm = mac.trim().toLowerCase();
    if (!trackedDevices.find(d => (d.mac || '').toLowerCase() === macNorm)) {
        trackedDevices.push({ mac: mac.trim(), alias: alias.trim(), enabled: enabled });
        renderTrackedDevices();
    }
}

function saveDevices() {
    $('#save-watchlist-status').text('Speichere...').css('color', 'black');
    
    // Update array from table
    let updatedDevices = [];
    $('#table-tracked tbody tr').each(function() {
        let alias = $(this).find('.edit-alias').val();
        let mac = $(this).find('td:eq(1)').text();
        let enabled = $(this).find('.edit-enabled').prop('checked');
        if (mac && alias !== undefined) {
            updatedDevices.push({ mac: mac.trim(), alias: alias.trim(), enabled: enabled });
        }
    });
    trackedDevices = updatedDevices;

    $.post('ajax.php', { action: 'save_devices', devices: JSON.stringify(trackedDevices) }, function(res) {
        if (res.success) {
            $('#save-watchlist-status').text('Gespeichert!').css('color', 'green');
            setTimeout(() => $('#save-watchlist-status').text(''), 2500);
            if (discoveredDevices.length > 0) {
                renderDiscoveryTable(); // Update watchlist badges
            }
        } else {
            $('#save-watchlist-status').text('Fehler beim Speichern').css('color', 'red');
        }
    });
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
</script>

<?php
LBWeb::lbfooter();
?>
