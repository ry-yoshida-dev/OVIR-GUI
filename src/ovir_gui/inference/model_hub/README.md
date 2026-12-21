# model_hub

## Overview

The Hugging Face account this computer downloads weights with: whether a repository shared on request can be downloaded, and logging in with the browser or an access token, stored where `hf auth login` stores it.

## Components

| Component | Description |
| --- | --- |
| [access.py](./access.py) | `WeightsAccess` tells whether the weights of a repository can be downloaded, or need a login or the owner's approval. |
| [access_error.py](./access_error.py) | `WeightsAccessError` stops a model from loading weights that need a login or the owner's approval. |
| [access_request.py](./access_request.py) | `AccessRequest` tells whether the account asked the owner for access, and whether the owner declined. |
| [account.py](./account.py) | `ModelHubAccount` checks access to repositories and where a request for access stands, logs in with the browser or a token, and logs out; a hub found unreachable is not asked again for a while. |
| [browser_login.py](./browser_login.py) | `BrowserLogin` holds the code a browser login waits on and the page approving it, and stops the wait when cancelled. |
| [client.py](./client.py) | `HubClient` sends the account's requests, waiting for a model loading offline instead of failing. |
| [offline_switch.py](./offline_switch.py) | `HubOfflineSwitch` loads a model from the files on this computer alone, where the hub refuses the account, while the account's requests on other threads wait for the loading instead of failing. |
