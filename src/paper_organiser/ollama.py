import json
from urllib.request import Request, urlopen


def ask_ollama(
    prompt,
    model="qwen3:4b-instruct",
    url="http://127.0.0.1:11434/api/generate",
    timeout=120,
):
    """Send a prompt to Ollama and return its JSON response.

    Parameters
    ----------
    prompt : str
        Instruction and source material to send to the model.
    model : str, optional
        Ollama model name.
    url : str, optional
        Address of Ollama's generation endpoint.
    timeout : int or float, optional
        Maximum time in seconds for the request.

    Returns
    -------
    dict
        Parsed JSON response from the model.

    Notes
    -----
    Connection, timeout and JSON errors are left to the caller to handle.
    """

    payload = {
        "model": model,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0,
        },
    }

    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=timeout) as response:
        result = json.load(response)

    return json.loads(result["response"])