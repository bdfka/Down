revoke insert, update, delete on table
  public.contacts,
  public.wallet_accounts,
  public.wallet_transactions,
  public.card_market_listings,
  public.user_cards,
  public.user_inventory,
  public.store_items,
  public.bot_username_aliases,
  public.bots,
  public.down_bots,
  public.system_bots,
  public.werw_moderators,
  public.down_bot_verifications,
  public.justus_app_control,
  public.justus_maintenance_bypass,
  public.justus_tree_event,
  public.justus_tree_event_progress
from public, anon, authenticated;
