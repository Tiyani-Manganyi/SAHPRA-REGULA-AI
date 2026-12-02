# SAHPRA REGULA AI — Frontend only

A React + TypeScript + Vite frontend for the SAHPRA REGULA AI regulatory intelligence workspace. This package contains frontend code and static assets only. It contains no backend services or database.

## Included frontend areas

- Public landing page and branded sign-up / sign-in screens
- Firebase email/password authentication, Google sign-in, email verification, password reset and password change
- Protected regulatory workspace and dashboard
- AI assistant chat interface
- Document library, knowledge base and compliance review screens
- Regulatory research, CTD/eCTD readiness, registration tracking, GMP, pharmacovigilance, clinical trials, labelling and variations workspaces
- Notifications, analytics, audit trail and team/permissions interfaces
- Styled email template examples in `public/email-templates/`

## Run locally

```bash
npm install
cp .env.example .env
# Add your Firebase Web App configuration to .env
npm run dev
```

## Firebase configuration

1. Create a project in the Firebase Console and register a Web App.
2. Copy its web configuration into `.env` using the `VITE_FIREBASE_*` variables.
3. In Firebase Authentication, enable **Email/Password** and **Google** providers.
4. Add `localhost` and your deployed frontend domain to Firebase Authentication's Authorized domains.
5. Configure the verification and password-reset email templates in Firebase Authentication. The HTML examples in `public/email-templates/` are visual templates for adapting the Firebase email design or an approved custom email service. Firebase's standard client SDK sends secure verification and reset links, not numeric email OTPs. Numeric OTP delivery and custom HTML email delivery require a trusted server-side email workflow; never put email-provider secrets in this frontend.

## Future FastAPI + RAG integration

Set `VITE_API_URL` to the future FastAPI base URL (default `http://localhost:8000/api`). The Axios API client automatically attaches the signed-in user's Firebase ID token as a Bearer token. FastAPI must verify that token server-side before allowing access to protected resources.

The AI, document, knowledge, storage and compliance interfaces are frontend screens. They require the future FastAPI + Python + RAG services to provide live data and processing. No backend service is included here.

## Important implementation notes

- The workspace requires a signed-in user with a verified email address.
- Password changes reauthenticate the user with their current password.
- Password reset uses Firebase's secure email action-code flow.
- Some workspace records are illustrative frontend preview data. They are not live SAHPRA decisions, official regulatory determinations or production audit records.
- Add server-side authorization, audit logging, validation, secure document storage and human review before production use.
