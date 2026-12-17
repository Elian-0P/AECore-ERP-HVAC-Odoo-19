{
    "name": "AECore Telegram",
    "summary": "Task and project status notifications over Telegram",
    "version": "19.0.1.0.0",
    "license": "LGPL-3",
    "depends": ["aecore"],
    "data": [
        "security/ir.model.access.csv",
        "data/cron.xml",
        "views/telegram_message_views.xml",
        "views/res_config_settings_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
}
