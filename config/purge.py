import os
import json
import urllib.request
import urllib.parse

APP_ID = os.getenv("APPLICATION_ID")
TOKEN = os.getenv("DISCORD_TOKEN")

if not APP_ID or not TOKEN:
    raise ValueError("APPLICATION_ID e DISCORD_TOKEN devem estar definidos no ambiente!")

BASE = f"https://discord.com/api/v10/applications/{APP_ID}"
HEADERS = {"Authorization": f"Bot {TOKEN}","Content-Type": "application/json"}

def api_request(method, url, data=None):
    """Faz uma requisição à API do Discord e retorna o JSON (ou None se 204)."""
    if data is not None:
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, headers=HEADERS, method=method, data=data)
    with urllib.request.urlopen(req) as resp:
        if resp.status == 204:
            return None
        return json.loads(resp.read().decode())

def list_commands(guild_id=None):
    """Lista comandos globais ou de uma guilda específica."""
    url = f"{BASE}/guilds/{guild_id}/commands" if guild_id else f"{BASE}/commands"
    return api_request("GET", url)

def delete_command(command_id, guild_id=None):
    """Deleta um comando global ou de guilda."""
    url = f"{BASE}/guilds/{guild_id}/commands/{command_id}" if guild_id else f"{BASE}/commands/{command_id}"
    api_request("DELETE", url)
    location = f"da guilda {guild_id}" if guild_id else "global"
    print(f"✅ Comando {command_id} ({location}) removido.")

def get_guilds():
    """Obtém a lista de guildas onde o bot está presente."""
    url = "https://discord.com/api/v10/users/@me/guilds"
    return api_request("GET", url)

def clear_all_commands():
    """Remove todos os comandos registrados (globais e de todas as guildas)."""
    print("🔄 Limpando comandos globais...")
    for cmd in list_commands():
        delete_command(cmd["id"])

    print("🔄 Buscando guildas...")
    guilds = get_guilds()
    for guild in guilds:
        guild_id = guild["id"]
        print(f"🔄 Limpando comandos da guilda {guild['name']} ({guild_id})...")
        for cmd in list_commands(guild_id):
            delete_command(cmd["id"], guild_id)
    print("✨ Todos os comandos foram removidos!")

if __name__ == "__main__":
    clear_all_commands()

### COMO USAR ###
'''1. Certifique-se de que as variáveis de ambiente APPLICATION_ID e DISCORD_TOKEN estão definidas no serviço do bot.
   2. Execute manualmente via console do Render:
     · No painel do serviço, vá em Shell (ou use o terminal local se tiver acesso).
     · Navegue até a pasta do script.
     · Execute:
       ```
       python cleanup_commands.py
       ```
   obs.: Se o script estiver em uma subpasta, ajuste o caminho.'''
