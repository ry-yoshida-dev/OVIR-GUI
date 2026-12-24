/** The server could not be reached or the connection broke while it answered, so the same request may work later. */
export class ConnectionLostError extends Error {
  constructor(options?: ErrorOptions) {
    super("The OVIR server cannot be reached.", options);
  }
}
