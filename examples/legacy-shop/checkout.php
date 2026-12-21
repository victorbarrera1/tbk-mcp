<?php
// Checkout written years ago and patched since
$host = "https://webpay3g.transbank.cl/rswebpaytransaction/api/webpay/v1.0/transactions";
$commerceCode = "597055555532";
$apiKeySecret = "8F3A1C9B7D2E4F6A0B1C2D3E4F5A6B7C8D9E0F1A2B3C4D5E6F7A8B9C0D1E2F3A";
$data = ["buy_order" => "pedido-tienda-online-2026-0001234", "amount" => 19990.50,
         "return_url" => "http://mitienda.cl/webpay/retorno"];
$response = $client->create($data);
