# middleware

## Overview

ASGI middleware wrapped around the application: `FramingHeaders` adds the `frame-ancestors` policy; `ConnectionKind` tells connection scopes apart and `ResponseMessageKind` the messages of a response.

## Components

| Component | Description |
| --- | --- |
| [connection_kind.py](./connection_kind.py) | `ConnectionKind` enumerates the types of an ASGI connection scope. |
| [framing_headers.py](./framing_headers.py) | `FramingHeaders` is ASGI middleware adding the `frame-ancestors` policy to every response. |
| [response_message_kind.py](./response_message_kind.py) | `ResponseMessageKind` enumerates the types of the ASGI messages sending an HTTP response. |
