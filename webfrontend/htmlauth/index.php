<?php
require_once "loxberry_system.php";
require_once "loxberry_web.php";

$L = LBSystem::readlanguage("language.ini");
$template_title = "UniFi Presence - " . ($L['GENERAL.SETTINGS'] ?? 'Settings');
$helplink = "https://wiki.loxberry.de/plugins/unifi_presence/start";
$helptemplate = "help.html";

$configfile = LBPCONFIGDIR . "/plugin.json";
$config = [];
if (file_exists($configfile)) {
    $config = json_decode(file_get_contents($configfile), true) ?: [];
}

// Handle save
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['save'])) {
    $config['unifi_host'] = $_POST['unifi_host'] ?? '';
    $config['unifi_port'] = (int)($_POST['unifi_port'] ?? 443);
    $config['unifi_site'] = $_POST['unifi_site'] ?? 'default';
    $config['unifi_type'] = $_POST['unifi_type'] ?? 'auto';
    $config['ssl_verify'] = isset($_POST['ssl_verify']);
    $config['poll_interval'] = (int)($_POST['poll_interval'] ?? 10);
    $config['absence_timeout'] = (int)($_POST['absence_timeout'] ?? 120);
    $config['mqtt_enabled'] = isset($_POST['mqtt_enabled']);
    $config['mqtt_topic_prefix'] = $_POST['mqtt_topic_prefix'] ?? 'unifi-presence';
    $config['mqtt_retain'] = isset($_POST['mqtt_retain']);

    if (!empty($_POST['unifi_user'])) {
        $config['unifi_user'] = $_POST['unifi_user'];
    }
    if (!empty($_POST['unifi_password'])) {
        $config['unifi_password'] = $_POST['unifi_password'];
    }

    // Optional custom MQTT settings
    $config['mqtt_host'] = $_POST['mqtt_host'] ?? '';
    $config['mqtt_port'] = !empty($_POST['mqtt_port']) ? (int)$_POST['mqtt_port'] : 0;
    $config['mqtt_user'] = $_POST['mqtt_user'] ?? '';
    if (!empty($_POST['mqtt_password'])) {
        $config['mqtt_password'] = $_POST['mqtt_password'];
    }

    // Preserve tracked_devices
    if (!isset($config['tracked_devices'])) {
        $config['tracked_devices'] = [];
    }

    file_put_contents($configfile, json_encode($config, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
    
    // The MQTT Gateway of the LoxBerry subscribes to the topics in this file
    $prefix = trim($config['mqtt_topic_prefix']) !== '' ? trim($config['mqtt_topic_prefix']) : 'unifi-presence';
    file_put_contents(LBPCONFIGDIR . "/mqtt_subscriptions.cfg", $prefix . "/#\n");

    // Notify running daemon to reload
    $pidfile = LBPDATADIR . "/daemon.pid";
    if (file_exists($pidfile)) {
        $pid = (int)trim(file_get_contents($pidfile));
        if ($pid > 0 && file_exists("/proc/$pid")) {
            @exec("kill -HUP $pid 2>/dev/null");
        }
    }
    $save_success = true;
}

LBWeb::lbheader($template_title, $helplink, $helptemplate);
?>

<link rel="stylesheet" href="css/style.css">
<script src="js/script.js"></script>

<div data-role="navbar">
    <ul>
        <li><a href="index.php" class="ui-btn-active"><?= $L['NAV.SETTINGS'] ?? 'Settings' ?></a></li>
        <li><a href="devices.php"><?= $L['NAV.DEVICES'] ?? 'Devices' ?></a></li>
        <li><a href="status.php"><?= $L['NAV.STATUS'] ?? 'Status' ?></a></li>
    </ul>
</div>

<?php if (isset($save_success)): ?>
<div style="color: green; font-weight: bold; margin: 10px 0;">
    <?= $L['SETTINGS.SAVE_SUCCESS'] ?? 'Settings saved successfully!' ?>
</div>
<?php endif; ?>

<form method="post" data-ajax="false">
    <h3><?= $L['SETTINGS.UNIFI_CONTROLLER'] ?? 'UniFi Controller' ?></h3>
    
    <div class="ui-field-contain">
        <label for="unifi_host"><?= $L['SETTINGS.HOST'] ?? 'Host/IP' ?></label>
        <input type="text" name="unifi_host" id="unifi_host" value="<?= htmlspecialchars($config['unifi_host'] ?? '') ?>">
    </div>
    
    <div class="ui-field-contain">
        <label for="unifi_port"><?= $L['SETTINGS.PORT'] ?? 'Port' ?></label>
        <input type="number" name="unifi_port" id="unifi_port" value="<?= htmlspecialchars($config['unifi_port'] ?? 443) ?>">
    </div>
    
    <div class="ui-field-contain">
        <label for="unifi_user"><?= $L['SETTINGS.USERNAME'] ?? 'Username' ?></label>
        <input type="text" name="unifi_user" id="unifi_user" value="" placeholder="Leave empty to keep current">
    </div>
    
    <div class="ui-field-contain">
        <label for="unifi_password"><?= $L['SETTINGS.PASSWORD'] ?? 'Password' ?></label>
        <input type="password" name="unifi_password" id="unifi_password" value="" placeholder="Leave empty to keep current">
    </div>
    
    <div class="ui-field-contain">
        <label for="unifi_site"><?= $L['SETTINGS.SITE'] ?? 'Site Name' ?></label>
        <input type="text" name="unifi_site" id="unifi_site" value="<?= htmlspecialchars($config['unifi_site'] ?? 'default') ?>">
    </div>
    
    <div class="ui-field-contain">
        <label for="unifi_type"><?= $L['SETTINGS.CONTROLLER_TYPE'] ?? 'Controller Type' ?></label>
        <select name="unifi_type" id="unifi_type" data-mini="true">
            <option value="auto" <?= ($config['unifi_type'] ?? 'auto') === 'auto' ? 'selected' : '' ?>><?= $L['SETTINGS.TYPE_AUTO'] ?? 'Auto-Detect' ?></option>
            <option value="unifios" <?= ($config['unifi_type'] ?? '') === 'unifios' ? 'selected' : '' ?>>UniFi OS</option>
            <option value="classic" <?= ($config['unifi_type'] ?? '') === 'classic' ? 'selected' : '' ?>>Classic</option>
        </select>
    </div>
    
    <div class="ui-field-contain">
        <label for="ssl_verify"><?= $L['SETTINGS.SSL_VERIFY'] ?? 'SSL Verify' ?></label>
        <input type="checkbox" name="ssl_verify" id="ssl_verify" <?= !empty($config['ssl_verify']) ? 'checked' : '' ?>>
    </div>
    
    <div class="ui-field-contain">
        <label></label>
        <button type="button" id="btn-test-conn" data-inline="true" class="ui-btn ui-corner-all ui-btn-b"><?= $L['SETTINGS.TEST_CONNECTION'] ?? 'Test Connection' ?></button>
        <span id="test-conn-result"></span>
    </div>

    <h3><?= $L['SETTINGS.POLLING'] ?? 'Polling Settings' ?></h3>
    
    <div class="ui-field-contain">
        <label for="poll_interval"><?= $L['SETTINGS.POLL_INTERVAL'] ?? 'Poll Interval (seconds)' ?></label>
        <input type="number" name="poll_interval" id="poll_interval" min="5" max="300" value="<?= htmlspecialchars($config['poll_interval'] ?? 10) ?>">
    </div>
    
    <div class="ui-field-contain">
        <label for="absence_timeout"><?= $L['SETTINGS.ABSENCE_TIMEOUT'] ?? 'Absence Timeout (seconds)' ?></label>
        <input type="number" name="absence_timeout" id="absence_timeout" min="30" max="600" value="<?= htmlspecialchars($config['absence_timeout'] ?? 120) ?>">
    </div>

    <h3><?= $L['SETTINGS.MQTT'] ?? 'MQTT Settings' ?></h3>
    
    <div class="ui-field-contain">
        <label for="mqtt_enabled"><?= $L['SETTINGS.MQTT_ENABLE'] ?? 'Enable MQTT' ?></label>
        <input type="checkbox" name="mqtt_enabled" id="mqtt_enabled" <?= !empty($config['mqtt_enabled']) ? 'checked' : '' ?>>
    </div>
    
    <div class="ui-field-contain">
        <label for="mqtt_topic_prefix"><?= $L['SETTINGS.MQTT_TOPIC'] ?? 'Topic Prefix' ?></label>
        <input type="text" name="mqtt_topic_prefix" id="mqtt_topic_prefix" value="<?= htmlspecialchars($config['mqtt_topic_prefix'] ?? 'unifi-presence') ?>">
    </div>
    
    <div class="ui-field-contain">
        <label for="mqtt_retain"><?= $L['SETTINGS.MQTT_RETAIN'] ?? 'Retain Messages' ?></label>
        <input type="checkbox" name="mqtt_retain" id="mqtt_retain" <?= !empty($config['mqtt_retain']) ? 'checked' : '' ?>>
    </div>

    <div data-role="collapsible" data-mini="true" data-collapsed="true" style="margin-top: 15px;">
        <h4><?= $L['SETTINGS.MQTT_CUSTOM_BROKER'] ?? 'Benutzerdefinierter MQTT Broker (Optional)' ?></h4>
        <p style="font-size: 12px; color: #666;"><?= $L['SETTINGS.MQTT_CUSTOM_HINT'] ?? 'Leer lassen, um die Standard-LoxBerry MQTT-Gateway-Einstellungen zu verwenden.' ?></p>
        
        <div class="ui-field-contain">
            <label for="mqtt_host">Broker Host/IP</label>
            <input type="text" name="mqtt_host" id="mqtt_host" value="<?= htmlspecialchars($config['mqtt_host'] ?? '') ?>" placeholder="Standard: localhost">
        </div>
        
        <div class="ui-field-contain">
            <label for="mqtt_port">Broker Port</label>
            <input type="number" name="mqtt_port" id="mqtt_port" value="<?= !empty($config['mqtt_port']) ? htmlspecialchars($config['mqtt_port']) : '' ?>" placeholder="Standard: 1883">
        </div>
        
        <div class="ui-field-contain">
            <label for="mqtt_user">Broker Username</label>
            <input type="text" name="mqtt_user" id="mqtt_user" value="<?= htmlspecialchars($config['mqtt_user'] ?? '') ?>" placeholder="Optional">
        </div>
        
        <div class="ui-field-contain">
            <label for="mqtt_password">Broker Password</label>
            <input type="password" name="mqtt_password" id="mqtt_password" value="" placeholder="Leave empty to keep current">
        </div>
    </div>

    <div style="text-align: center; margin-top: 20px;">
        <button type="submit" name="save" class="ui-btn ui-corner-all ui-btn-b ui-btn-inline"><?= $L['SETTINGS.SAVE'] ?? 'Save Settings' ?></button>
    </div>
</form>

<hr>
<h3><?= $L['DAEMON.CONTROL'] ?? 'Daemon Control' ?></h3>
<div id="daemon-status" style="margin-bottom: 10px; font-weight: bold;">Loading status...</div>
<button type="button" class="ui-btn ui-corner-all ui-btn-inline" onclick="controlDaemon('start')"><?= $L['DAEMON.START'] ?? 'Start' ?></button>
<button type="button" class="ui-btn ui-corner-all ui-btn-inline" onclick="controlDaemon('stop')"><?= $L['DAEMON.STOP'] ?? 'Stop' ?></button>
<button type="button" class="ui-btn ui-corner-all ui-btn-inline" onclick="controlDaemon('restart')"><?= $L['DAEMON.RESTART'] ?? 'Restart' ?></button>

<script>
$(document).ready(function() {
    $('#btn-test-conn').click(function() {
        $('#test-conn-result').text('Testing...').css('color', 'black');
        $.post('ajax.php', {
            action: 'test_connection',
            host: $('#unifi_host').val(),
            port: $('#unifi_port').val(),
            user: $('#unifi_user').val(),
            pass: $('#unifi_password').val(),
            site: $('#unifi_site').val(),
            type: $('#unifi_type').val()
        }, function(res) {
            if (res.success) {
                $('#test-conn-result').text('Success! ' + res.message).css('color', 'green');
            } else {
                $('#test-conn-result').text('Error: ' + res.message).css('color', 'red');
            }
        }).fail(function() {
            $('#test-conn-result').text('Error connecting to backend').css('color', 'red');
        });
    });

    updateDaemonStatus();
    setInterval(updateDaemonStatus, 5000);
});

function controlDaemon(cmd) {
    $('#daemon-status').text('Processing ' + cmd + '...').css('color', 'blue');
    $.post('ajax.php', { action: 'daemon_control', cmd: cmd }, function(res) {
        setTimeout(updateDaemonStatus, 1500);
    }).fail(function() {
        $('#daemon-status').text('Error executing command').css('color', 'red');
    });
}

function updateDaemonStatus() {
    $.get('ajax.php', { action: 'get_status' }, function(res) {
        if (res.success && res.data && res.data.daemon_status === 'running') {
            $('#daemon-status').text('Status: Running').css('color', 'green');
        } else {
            $('#daemon-status').text('Status: Stopped').css('color', 'red');
        }
    }).fail(function() {
        $('#daemon-status').text('Status: Unknown').css('color', 'orange');
    });
}
</script>

<?php
LBWeb::lbfooter();
?>
