<?php
header('Content-Type: application/json');
require_once "loxberry_system.php";

$action = $_REQUEST['action'] ?? '';
$configfile = LBPCONFIGDIR . "/plugin.json";

function getConfig() {
    global $configfile;
    if (file_exists($configfile)) {
        return json_decode(file_get_contents($configfile), true) ?: [];
    }
    return [];
}

function saveConfig($config) {
    global $configfile;
    $tmpfile = $configfile . ".tmp";
    file_put_contents($tmpfile, json_encode($config, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
    rename($tmpfile, $configfile);
    reloadDaemon();
}

function reloadDaemon() {
    $pidfile = LBPDATADIR . "/daemon.pid";
    if (file_exists($pidfile)) {
        $pid = (int)trim(file_get_contents($pidfile));
        if ($pid > 0 && file_exists("/proc/$pid")) {
            @exec("kill -HUP $pid 2>/dev/null");
        }
    }
}

function getPython() {
    $venv = LBPDATADIR . "/venv/bin/python3";
    if (file_exists($venv)) { return $venv; }
    return "python3";
}

switch ($action) {
    case 'get_config':
        echo json_encode(["success" => true, "data" => getConfig()]);
        break;

    case 'get_status':
        $pidfile = LBPDATADIR . "/daemon.pid";
        $isRunning = false;
        if (file_exists($pidfile)) {
            $pid = (int)trim(file_get_contents($pidfile));
            if ($pid > 0 && file_exists("/proc/$pid")) {
                $isRunning = true;
            }
        }

        $statusfile = LBPDATADIR . "/status.json";
        $data = [];
        if (file_exists($statusfile)) {
            $data = json_decode(file_get_contents($statusfile), true) ?: [];
        }

        if (!$isRunning) {
            $data['daemon_status'] = 'stopped';
            $data['controller_connected'] = false;
            $data['mqtt_connected'] = false;
        } else {
            $data['daemon_status'] = 'running';
        }

        if (!isset($data['devices'])) {
            $data['devices'] = [];
        }

        echo json_encode(["success" => true, "data" => $data]);
        break;

    case 'test_connection':
        $cfg = getConfig();
        $rawHost = trim($_POST['host'] ?? '');
        $rawPort = trim($_POST['port'] ?? '');
        $rawUser = trim($_POST['user'] ?? '');
        $rawPass = trim($_POST['pass'] ?? '');
        $rawSite = trim($_POST['site'] ?? '');
        $rawType = trim($_POST['type'] ?? '');

        $host = escapeshellarg($rawHost !== '' ? $rawHost : ($cfg['unifi_host'] ?? '192.168.1.1'));
        $port = escapeshellarg($rawPort !== '' ? $rawPort : ($cfg['unifi_port'] ?? '443'));
        $user = escapeshellarg($rawUser !== '' ? $rawUser : ($cfg['unifi_user'] ?? ''));
        $pass = escapeshellarg($rawPass !== '' ? $rawPass : ($cfg['unifi_password'] ?? ''));
        $site = escapeshellarg($rawSite !== '' ? $rawSite : ($cfg['unifi_site'] ?? 'default'));
        $type = escapeshellarg($rawType !== '' ? $rawType : ($cfg['unifi_type'] ?? 'auto'));

        $python = getPython();
        $script = LBPBINDIR . "/unifi_api.py";
        $cmd = "$python $script --test --host $host --port $port --user $user --pass $pass --site $site --type $type 2>&1";
        exec($cmd, $output, $return_var);

        $raw = implode("", $output);
        if ($return_var === 0) {
            $result = json_decode($raw, true);
            if ($result && isset($result['success']) && $result['success']) {
                $msg = "Connected! Version: " . ($result['version'] ?? 'unknown');
                $msg .= " (" . ($result['is_unifi_os'] ? 'UniFi OS' : 'Classic') . ")";
                echo json_encode(["success" => true, "message" => $msg]);
            } else {
                echo json_encode(["success" => false, "message" => $result['message'] ?? $raw]);
            }
        } else {
            echo json_encode(["success" => false, "message" => $raw ?: "Command failed with exit code $return_var"]);
        }
        break;

    case 'discover_devices':
        $cfg = getConfig();
        $host = escapeshellarg($cfg['unifi_host'] ?? '192.168.1.1');
        $port = escapeshellarg($cfg['unifi_port'] ?? '443');
        $user = escapeshellarg($cfg['unifi_user'] ?? '');
        $pass = escapeshellarg($cfg['unifi_password'] ?? '');
        $site = escapeshellarg($cfg['unifi_site'] ?? 'default');

        $python = getPython();
        $script = LBPBINDIR . "/unifi_api.py";
        $cmd = "$python $script --discover --host $host --port $port --user $user --pass $pass --site $site 2>&1";
        exec($cmd, $output, $return_var);

        $raw = implode("", $output);
        if ($return_var === 0) {
            $res = json_decode($raw, true);
            if ($res !== null) {
                echo json_encode(["success" => true, "data" => $res]);
            } else {
                echo json_encode(["success" => false, "message" => "Invalid response: " . substr($raw, 0, 500)]);
            }
        } else {
            echo json_encode(["success" => false, "message" => $raw ?: "Discovery failed"]);
        }
        break;

    case 'daemon_control':
        $allowed = ['start', 'stop', 'restart', 'status'];
        $cmd = $_POST['cmd'] ?? $_GET['cmd'] ?? 'status';
        if (!in_array($cmd, $allowed)) {
            echo json_encode(["success" => false, "message" => "Invalid command"]);
            break;
        }
        $script = LBPBINDIR . "/daemon_control.sh";
        $exec_cmd = "bash " . escapeshellarg($script) . " " . escapeshellarg($cmd) . " 2>&1";
        exec($exec_cmd, $output, $return_var);
        echo json_encode([
            "success" => ($cmd === 'status') ? ($return_var === 0) : true,
            "message" => implode("\n", $output),
            "running" => ($return_var === 0)
        ]);
        break;

    case 'save_devices':
        $devicesStr = $_POST['devices'] ?? '[]';
        $devices = json_decode($devicesStr, true);
        if ($devices !== null) {
            $config = getConfig();
            $config['tracked_devices'] = $devices;
            saveConfig($config);
            echo json_encode(["success" => true, "message" => "Watchlist saved"]);
        } else {
            echo json_encode(["success" => false, "message" => "Invalid devices data"]);
        }
        break;

    default:
        echo json_encode(["success" => false, "message" => "Unknown action: $action"]);
        break;
}
?>
