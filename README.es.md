# tbk-mcp

**Servidor MCP no oficial para Webpay Plus de Transbank.** Tu asistente de código (Claude Code, Codex, Cursor, OpenCode...) puede crear pagos de prueba, confirmarlos, reembolsarlos y revisar tu integración buscando los errores que normalmente aparecen recién en producción.

![demo de tbk-mcp](docs/demo.gif)

> No está afiliado ni respaldado por Transbank. "Transbank" y "Webpay" son marcas de sus dueños. Este proyecto usa su API REST pública.

## Por qué

Los asistentes escriben integraciones Webpay de memoria, y esa memoria está desactualizada: la API SOAP, URLs `v1.0`, validar `vci`, olvidar el caso `TBK_TOKEN` cuando el comprador anula. Además no pueden probar lo que escribieron, porque el flujo necesita un token, un navegador y las tarjetas de prueba. tbk-mcp les da la API real en el ambiente de integración y un revisor que conoce los errores típicos.

## Instalación

```bash
claude mcp add tbk -- uvx --from git+https://github.com/victorbarrera1/tbk-mcp tbk-mcp
```

Para Codex, Cursor y otros clientes, mira el [README en inglés](README.md#install).

## Qué puede hacer

- Crear, confirmar, consultar, reembolsar y capturar transacciones de Webpay Plus y Webpay Plus Mall.
- Entregar las tarjetas de prueba, el RUT y la clave del ambiente de integración.
- Explicar qué recibe tu `return_url` cuando el pago se aprueba, se anula o expira.
- Revisar un proyecto con `tbk-mcp doctor .` (también sirve en CI).

## Seguridad

- **Integración por defecto:** sin configuración todo va al ambiente de integración con las credenciales públicas de prueba. No se mueve plata real.
- **Producción en solo lectura:** con `TBK_ENV=production` solo funciona consultar estado. Crear, confirmar, reembolsar y capturar requieren además `TBK_ALLOW_PRODUCTION_WRITES=yes`.
- **La llave secreta nunca se devuelve** en ninguna herramienta.

## Licencia

[MIT](LICENSE)
