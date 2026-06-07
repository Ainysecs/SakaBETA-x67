import logging
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.reloader')

class CoreGearReloader(commands.Cog):
    """Módulo dedicado exclusivamente à manutenção e recarregamento da memória (CoreGear)."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_reload_msgs(self) -> dict:
        """Busca os textos de recarregamento baseados no idioma global."""
        if not hasattr(self.bot, 'config'):
            return {}
            
        idioma = self.bot.config.get("saka.idioma_base", "pt_br")
        idioma_normalizado = idioma.replace("-", "_").lower()
        
        return self.bot.config.get(f"locales.{idioma_normalizado}.admin.reloader", {})

    @app_commands.command(name="rconfig", description="[ADMIN] Recarrega as configurações globais da Saka (CoreGear).")
    @app_commands.default_permissions(manage_guild=True)
    async def reload_config(self, interaction: discord.Interaction):
        
        msgs = self._get_reload_msgs()
        
        try:
            # ✅ ATUALIZADO: Agora checa e invoca o 'reload()' do seu config.py
            if hasattr(self.bot, 'config') and hasattr(self.bot.config, 'reload'):
                
                # Executa a limpeza e leitura recursiva da memória
                self.bot.config.reload()
                
                sucesso_msg = msgs.get("success", "✅ Configurações recarregadas com sucesso!")
                await interaction.response.send_message(sucesso_msg, ephemeral=True)
            else:
                erro_motor = msgs.get("no_engine", "❌ O motor não suporta a função de 'reload()'.")
                await interaction.response.send_message(erro_motor, ephemeral=True)
                
        except Exception as e:
            logger.error(f"Erro crítico ao recarregar config: {e}", exc_info=True)
            erro_fatal = msgs.get("fatal_error", "❌ Erro ao recarregar: {error}").replace("{error}", str(e))
            await interaction.response.send_message(erro_fatal, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(CoreGearReloader(bot))
