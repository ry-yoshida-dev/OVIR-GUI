/** Port of the server started for the browser tests; another can be chosen when this one is taken. */
export const SERVER_PORT = Number(process.env.OVIR_GUI_E2E_PORT ?? "18765");

/** Access token of the address the browser opens first. */
export const ACCESS_TOKEN = "end-to-end";
