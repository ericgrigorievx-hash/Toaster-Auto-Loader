# Workshop Publishing

The application uses App ID `2994020` and Valve's `workshop_build_item` flow.

1. Build and validate the content folder.
2. Generate a temporary VDF file.
3. Run SteamCMD with the Steam account username and temporary password.
4. Prompt for Steam Guard when SteamCMD requests it.
5. Read the updated `publishedfileid` from the VDF.
6. Save that ID to `project.json`; subsequent publications update the same item.

The application does not store the password or Steam Guard code. A username may be stored for convenience. First publication can require acceptance of the Steam Workshop legal agreement.
