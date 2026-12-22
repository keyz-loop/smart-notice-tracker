# Privacy Policy (Draft — Review Before Public Launch)

**Effective Date:** Draft (pending owner review)

Smart Notice Tracker is an independent public utility application. It is **not affiliated with or endorsed by any government body**.

## 1. Information We Collect
- **No Mandatory Account:** We do not require your name, phone number, email address, password, Aadhaar, or identity documents.
- **Anonymous Installation Token:** On first launch, the app creates a random installation identifier so the server can store your trackers, language preference, saved notices, and reminders. Only a salted cryptographic hash of your token is stored on the server.
- **Optional Preferences:** Language, category interests, state/district, education level hint, keywords, and age range (only if you choose to enable Smart Matching).
- **Optional Push Token:** Firebase Cloud Messaging device token, only if you enable notifications.
- **Optional Feedback:** Subject, message, and optional contact email if you submit a bug or correction report.

## 2. How We Use Data
- To monitor public websites you select and alert you about new or updated notices.
- To rank notices by your optional preferences and generate summaries in your selected language.
- To improve source reliability and fix incorrect summaries.

## 3. Data Sharing & Third Parties
- Public URLs are monitored anonymously on our backend — individual user identities are never sent to monitored websites.
- If an external AI provider is enabled by the operator, only public notice text (never your personal preferences or tokens) is sent for summarization.
- If Firebase Cloud Messaging is enabled, notification titles/bodies pass through Google FCM infrastructure.

## 4. Your Control & Deletion
- You can export your tracker configuration as JSON or generate a one-time recovery code.
- You can permanently delete all installation data (trackers, reminders, preferences, inbox) at any time from **Settings → Backup, Recovery & Data Deletion**.
