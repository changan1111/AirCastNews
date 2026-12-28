# Licensing (offline, same scheme as ClipStage)

1. Run the normal installer. Near the end it shows this computer's **Client ID**.
2. Send it to your supplier, who makes a key with the AirCast vendor tool (not the ClipStage one). The supplier runs `keygen.py init` on AirCast once before giving it out; until then no key is accepted.
3. Paste the key into the installer. Or press Enter and paste it later on the **Activate AirCast** screen in the browser.

Docker: there is no installer step; open AirCast in the browser and activate there.

* A key works on one computer only. It may have an expiry date.
* Without a valid key AirCast is locked (only the activation and sign-in screens work). Nothing is deleted.
* Renew before expiry in **Admin > Licence**; after expiry the activation screen appears.
* Older `.aircast-licence` files no longer work.
* The key format is `base64url({"c": client id, "e": "YYYY-MM-DD" or "", "f": []}).base64url(Ed25519 signature)`. AirCast ignores `f`.
