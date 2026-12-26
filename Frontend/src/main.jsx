// index.js
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";
import { AuthProvider } from "react-oidc-context";

const cognitoAuthConfig = {
  authority: "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_QrwbyLorH",
  client_id: "3p372teectemts0ats8mnr9o83",
  redirect_uri: "http://localhost:5173",
  response_type: "code",
  scope: "phone openid email",
  // After login, remove ?code=...&state=... from the URL so a refresh doesn't
  // try to use the same one-time code again.
  onSigninCallback: () => {
    window.history.replaceState({}, document.title, window.location.pathname);
  },
};

const root = ReactDOM.createRoot(document.getElementById("root"));

// wrap the application with AuthProvider
root.render(
  <React.StrictMode>
    <AuthProvider {...cognitoAuthConfig}>
      <App />
    </AuthProvider>
  </React.StrictMode>
);