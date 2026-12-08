
import React from "react";
import ReactDOM from "react-dom/client";

import App from "./App";
import AuthPage from "./AuthPage";

import {
  AuthProvider,
  useAuth,
} from "./AuthContext";

import "./styles.css";

function Root() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="auth-page">
        <div className="auth-main">
          <div className="loader-orbit">
            <span>✂</span>
          </div>
          <p>Checking your account...</p>
        </div>
      </div>
    );
  }

  return user ? <App /> : <AuthPage />;
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AuthProvider>
      <Root />
    </AuthProvider>
  </React.StrictMode>
);
