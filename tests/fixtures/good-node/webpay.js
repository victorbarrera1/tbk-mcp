// Webpay Plus with the official SDK, integration environment
const { WebpayPlus } = require("transbank-sdk");
const tx = new WebpayPlus.Transaction();

async function start(req, res) {
  const r = await tx.create(req.order.id, req.session.id, 15000, process.env.RETURN_URL);
  res.redirect(`${r.url}?token_ws=${r.token}`);
}

async function back(req, res) {
  const q = { ...req.query, ...req.body };
  if (q.TBK_TOKEN || !q.token_ws) return res.send("Pago cancelado");
  const r = await tx.commit(q.token_ws);
  if (r.response_code === 0 && r.status === "AUTHORIZED") return res.send("Pagado");
  return res.send("Rechazado");
}
module.exports = { start, back };
