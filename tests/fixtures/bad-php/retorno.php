<?php
$token = $_GET["token_ws"];
$result = $client->status($token);
if ($result->vci == "TSY") { echo "Pago aprobado"; }
