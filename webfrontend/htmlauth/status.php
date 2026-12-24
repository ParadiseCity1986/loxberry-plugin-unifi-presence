<?php
require_once "loxberry_system.php";
require_once "loxberry_web.php";

$L = LBSystem::readlanguage("language.ini");
$template_title = "UniFi Presence - " . ($L['NAV.STATUS'] ?? 'Status');
$helplink = "https://wiki.loxberry.de/plugins/unifi_presence/start";
$helptemplate = "help.html";

LBWeb::lbheader($template_title, $helplink, $helptemplate);
?>

<link rel="stylesheet" href="css/style.css">
<script src="js/script.js"></script>

<div data-role="navbar">
    <ul>
        <li><a href="index.php"><?= $L['NAV.SETTINGS'] ?? 'Settings' ?></a></li>
        <li><a href="devices.php"><?= $L['NAV.DEVICES'] ?? 'Devices' ?></a></li>
        <li><a href="status.php" class="ui-btn-active"><?= $L['NAV.STATUS'] ?? 'Status' ?></a></li>
    </ul>
</div>

<div class="status-panel" style="background: #f4f4f4; padding: 15px; border-radius: 5px; margin-bottom: 20px;">
    <h3><?= $L['STATUS.DAEMON'] ?? 'Daemon Status' ?></h3>
    <p>
        <strong>Status:</strong> <span id="daemon-badge" style="padding: 3px 8px; border-radius: 12px; color: white; background: gray;">Unknown</span><br>
        <strong>Controller:</strong> <span id="ctrl-conn">Unknown</span><br>
        <strong>MQTT:</strong> <span id="mqtt-conn">Unknown</span><br>
        <strong>Last Poll:</strong> <span id="last-poll">Never</span>
    </p>
    <a href="/admin/system/tools/logfile.cgi?logfile=plugins/unifi_presence/daemon.log&header=html&format=template" target="_blank" class="ui-btn ui-corner-all ui-btn-inline ui-mini"><?= $L['STATUS.LOG'] ?? 'View Log' ?></a>
</div>

<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
    <h3 style="margin: 0;"><?= $L['STATUS.DEVICES'] ?? 'Device Status' ?></h3>
    <button type="button" id="btn-toggle-col-panel" class="ui-btn ui-corner-all ui-btn-inline ui-mini" style="margin: 0;">⚙ <?= $L['STATUS.COLUMNS_CONFIG'] ?? 'Spalten anpassen' ?></button>
</div>

<!-- Column customization panel -->
<div id="col-config-panel" style="display: none; background: #fafafa; border: 1px solid #ddd; border-radius: 5px; padding: 12px 15px; margin-bottom: 15px;">
    <div style="font-weight: bold; margin-bottom: 8px;"><?= $L['STATUS.COLUMNS_CONFIG'] ?? 'Spalten anpassen' ?>:</div>
    <div style="display: flex; flex-wrap: wrap; gap: 12px 20px;">
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-mac" checked> <?= $L['STATUS.MAC'] ?? 'MAC' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-ip" checked> <?= $L['STATUS.IP'] ?? 'IP' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-signal" checked> <?= $L['STATUS.SIGNAL'] ?? 'Signal (RSSI)' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-ssid" checked> <?= $L['STATUS.SSID'] ?? 'SSID' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-ap" checked> <?= $L['STATUS.AP'] ?? 'Access Point' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-ap-mac" checked> <?= $L['STATUS.AP_MAC'] ?? 'AP MAC' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-uptime" checked> <?= $L['STATUS.UPTIME'] ?? 'Uptime' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-tech" checked> <?= $L['STATUS.TECHNOLOGY'] ?? 'Technologie' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-channel"> <?= $L['STATUS.CHANNEL'] ?? 'Kanal' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-vendor"> <?= $L['STATUS.VENDOR'] ?? 'Hersteller' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-tx"> <?= $L['STATUS.TX_RATE'] ?? 'TX Rate' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-rx"> <?= $L['STATUS.RX_RATE'] ?? 'RX Rate' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-last-seen" checked> <?= $L['STATUS.LAST_SEEN'] ?? 'Zuletzt gesehen' ?></label>
        <label style="cursor: pointer; font-size: 13px;"><input type="checkbox" class="col-toggle" data-col="col-state-since" checked> <?= $L['STATUS.STATE_SINCE'] ?? 'Status seit' ?></label>
    </div>
</div>

<table id="table-status" class="device-table" style="width: 100%;">
    <thead>
        <tr>
            <th class="col-device"><?= $L['STATUS.DEVICE'] ?? 'Gerät' ?></th>
            <th class="col-mac"><?= $L['STATUS.MAC'] ?? 'MAC' ?></th>
            <th class="col-state"><?= $L['STATUS.STATE'] ?? 'Status' ?></th>
            <th class="col-ip"><?= $L['STATUS.IP'] ?? 'IP' ?></th>
            <th class="col-signal"><?= $L['STATUS.SIGNAL'] ?? 'Signal' ?></th>
            <th class="col-ssid"><?= $L['STATUS.SSID'] ?? 'SSID' ?></th>
            <th class="col-ap"><?= $L['STATUS.AP'] ?? 'Access Point' ?></th>
            <th class="col-ap-mac"><?= $L['STATUS.AP_MAC'] ?? 'AP MAC' ?></th>
            <th class="col-uptime"><?= $L['STATUS.UPTIME'] ?? 'Uptime' ?></th>
            <th class="col-tech"><?= $L['STATUS.TECHNOLOGY'] ?? 'Technologie' ?></th>
            <th class="col-channel"><?= $L['STATUS.CHANNEL'] ?? 'Kanal' ?></th>
            <th class="col-vendor"><?= $L['STATUS.VENDOR'] ?? 'Hersteller' ?></th>
            <th class="col-tx"><?= $L['STATUS.TX_RATE'] ?? 'TX' ?></th>
            <th class="col-rx"><?= $L['STATUS.RX_RATE'] ?? 'RX' ?></th>
            <th class="col-last-seen"><?= $L['STATUS.LAST_SEEN'] ?? 'Zuletzt gesehen' ?></th>
            <th class="col-state-since"><?= $L['STATUS.STATE_SINCE'] ?? 'Status seit' ?></th>
        </tr>
    </thead>
    <tbody></tbody>
</table>

<script>
var colPreferences = {
    'col-mac': true,
    'col-ip': true,
    'col-signal': true,
    'col-ssid': true,
    'col-ap': true,
    'col-ap-mac': true,
    'col-uptime': true,
    'col-tech': true,
    'col-channel': false,
    'col-vendor': false,
    'col-tx': false,
    'col-rx': false,
    'col-last-seen': true,
    'col-state-since': true
};

function loadColPreferences() {
    try {
        let saved = localStorage.getItem('unifi_presence_status_cols');
        if (saved) {
            colPreferences = Object.assign({}, colPreferences, JSON.parse(saved));
        }
    } catch (e) {}

    $('.col-toggle').each(function() {
        let col = $(this).data('col');
        if (col in colPreferences) {
            $(this).prop('checked', colPreferences[col]);
        }
    });
    applyColumnVisibility();
}

function saveColPreferences() {
    $('.col-toggle').each(function() {
        let col = $(this).data('col');
        colPreferences[col] = $(this).prop('checked');
    });
    try {
        localStorage.setItem('unifi_presence_status_cols', JSON.stringify(colPreferences));
    } catch (e) {}
    applyColumnVisibility();
}

function applyColumnVisibility() {
    for (let col in colPreferences) {
        if (colPreferences[col]) {
            $('.' + col).show();
        } else {
            $('.' + col).hide();
        }
    }
}

function updateStatus() {
    $.get('ajax.php', { action: 'get_status' }, function(res) {
        if (res.success && res.data) {
            let data = res.data;
            
            // Daemon status
            if (data.daemon_status === 'running') {
                $('#daemon-badge').text('Running').css('background', '#28a745');
            } else {
                $('#daemon-badge').text('Stopped').css('background', '#dc3545');
            }
            
            $('#ctrl-conn').text(data.controller_connected ? 'Connected' : 'Disconnected')
                         .css('color', data.controller_connected ? '#28a745' : '#dc3545');
            $('#mqtt-conn').text(data.mqtt_connected ? 'Connected' : 'Disconnected')
                         .css('color', data.mqtt_connected ? '#28a745' : '#dc3545');
            
            if (data.last_poll) {
                $('#last-poll').text(new Date(data.last_poll * 1000).toLocaleString());
            }

            // Devices
            let devices = [];
            for (let name in data.devices) {
                let dev = data.devices[name];
                dev.name = name;
                devices.push(dev);
            }
            
            devices.sort((a, b) => (b.state === 'present') - (a.state === 'present'));
            
            let html = '';
            if (devices.length === 0) {
                html = '<tr><td colspan="16" style="text-align: center; color: #888; padding: 20px;">Keine aktiven überwachten Geräte gefunden. Füge Geräte unter &quot;Geräte&quot; zur Watchlist hinzu.</td></tr>';
            } else {
                devices.forEach(function(dev) {
                    let stateCircle = dev.state === 'present' 
                        ? '<span class="badge-online">● Present</span>' 
                        : dev.state === 'unknown'
                        ? '<span class="badge-unknown">? Unknown</span>'
                        : '<span class="badge-offline">○ Absent</span>';
                    
                    let signalBar = '';
                    if (dev.rssi && dev.rssi !== 0) {
                        let pct = Math.max(0, Math.min(100, 100 - (Math.abs(dev.rssi) - 40)));
                        let expText = (dev.experience && dev.experience !== '-') ? ` (${dev.experience})` : '';
                        signalBar = `${dev.rssi} dBm${expText}<div style="width: 40px; height: 5px; background: #ccc; display: inline-block; vertical-align: middle; margin-left: 5px;"><div style="width: ${pct}%; height: 100%; background: #28a745;"></div></div>`;
                    } else {
                        signalBar = '-';
                    }
                    
                    let lastSeen = dev.last_seen || (dev.last_seen_epoch ? relativeTime(dev.last_seen_epoch) : '-');
                    let stateSince = dev.state_since ? relativeTime(dev.state_since) : '-';
                    let uptimeDisplay = dev.uptime_formatted || (dev.uptime ? dev.uptime + 's' : '-');

                    html += `<tr>
                        <td class="col-device"><strong>${escapeHtml(dev.name)}</strong></td>
                        <td class="col-mac" style="font-family: monospace;">${escapeHtml(dev.mac)}</td>
                        <td class="col-state">${stateCircle}</td>
                        <td class="col-ip">${escapeHtml(dev.ip || '-')}</td>
                        <td class="col-signal">${signalBar}</td>
                        <td class="col-ssid">${escapeHtml(dev.ssid || '-')}</td>
                        <td class="col-ap">${escapeHtml(dev.ap || '-')}</td>
                        <td class="col-ap-mac" style="font-family: monospace; font-size: 11px;">${escapeHtml(dev.ap_mac || '-')}</td>
                        <td class="col-uptime">${escapeHtml(uptimeDisplay)}</td>
                        <td class="col-tech">${escapeHtml(dev.technology || '-')}</td>
                        <td class="col-channel">${escapeHtml(dev.channel || '-')}</td>
                        <td class="col-vendor">${escapeHtml(dev.vendor || '-')}</td>
                        <td class="col-tx">${dev.tx_rate_mbps ? dev.tx_rate_mbps + ' M' : '-'}</td>
                        <td class="col-rx">${dev.rx_rate_mbps ? dev.rx_rate_mbps + ' M' : '-'}</td>
                        <td class="col-last-seen">${escapeHtml(lastSeen)}</td>
                        <td class="col-state-since">${escapeHtml(stateSince)}</td>
                    </tr>`;
                });
            }
            $('#table-status tbody').html(html);
            applyColumnVisibility();
        }
    });
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function relativeTime(timestamp) {
    let diff = Math.floor(Date.now() / 1000) - timestamp;
    if (diff < 60) return diff + ' sec ago';
    if (diff < 3600) return Math.floor(diff / 60) + ' min ago';
    if (diff < 86400) return Math.floor(diff / 3600) + ' hr ago';
    return Math.floor(diff / 86400) + ' days ago';
}

$(document).ready(function() {
    loadColPreferences();

    $('#btn-toggle-col-panel').click(function() {
        $('#col-config-panel').slideToggle();
    });

    $('.col-toggle').change(function() {
        saveColPreferences();
    });

    updateStatus();
    setInterval(updateStatus, 5000);
});
</script>

<?php
LBWeb::lbfooter();
?>
