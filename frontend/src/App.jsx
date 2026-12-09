import { useEffect, useState } from "react";
import Terms from "./pages/Terms";
import {
  Navigate,
  Route,
  Routes,
  useNavigate,
  useParams,
} from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import Appointments from "./pages/Appointments";
import MLClassifier from "./pages/MLClassifier";
import Login from "./pages/Login";
import SignUp from "./pages/SignUp";
import Profile from "./pages/Profile";
import Reviews from "./pages/Reviews";
import ProfessorPage from "./pages/ProfessorPage";
import GroupChat from "./pages/GroupChat";
import NotFound from "./pages/NotFound";
import { getUser, restoreSession } from "./api";
import Verification from "./pages/Verification";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";

// the pages still say goTo("profile"), this is the url for each page name
const urls = {
  login: "/login",
  signup: "/signup",
  dashboard: "/dashboard",
  appointments: "/appointments",
  "ml-classifier": "/ml-classifier",
  profile: "/profile",
  reviews: "/reviews",
  groups: "/groups",
  verification: "/verification",
  forgot: "/forgot-password",
};

// application pages are only for verified students (account_status is "open")
// logged-out users go to /login, unverified students need to finish verification first
function RequireVerified({ children }) {
  const user = getUser();

  if (user === null) {
    return <Navigate to="/login" replace />;
  }

  if (user.account_status !== "open") {
    return <Navigate to="/verification" replace />;
  }

  return children;
}

// verification page is only for logged in users (who are unverified)
function RequireUnverified({ children }) {
  const user = getUser();

  if (user === null) {
    return <Navigate to="/login" replace />;
  }

  if (user.account_status === "open") {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

// where a logged in student belongs: verified students use the app, others verify first
function homePath(user) {
  return user.account_status === "open" ? "/dashboard" : "/verification";
}

// any logged in student, verified or not (account page)
function RequireLogin({ children }) {
  if (getUser() === null) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

// login and sign up make no sense when you are already logged in
function LoggedOutOnly({ children }) {
  const user = getUser();

  if (user !== null) {
    return <Navigate to={homePath(user)} replace />;
  }
  return children;
}

function Home() {
  const user = getUser();

  return <Navigate to={user === null ? "/login" : homePath(user)} replace />;
}

// the professor id comes from the url, like /professors/12
function ProfessorRoute({ goTo }) {
  const { professorId } = useParams();
  return <ProfessorPage goTo={goTo} professorId={Number(professorId)} />;
}

function App() {
  const navigate = useNavigate();
  // route guards read the in-memory user, so wait until a saved login has been restored
  const [ready, setReady] = useState(false);

  function goTo(page) {
    navigate(urls[page]);
  }

  useEffect(() => {
    function handleAuthExpired() {
      navigate("/login");
    }
    //install listener, then unmount and uninstall
    window.addEventListener("auth-expired", handleAuthExpired);
    return () => {
      window.removeEventListener("auth-expired", handleAuthExpired);
    };
  }, [navigate]);

  useEffect(() => {
    restoreSession().finally(() => setReady(true));
  }, []);

  function openProfessor(id) {
    navigate("/professors/" + id);
  }

  if (!ready) {
    return <p role="status">Loading...</p>;
  }

  return (
    <Routes>
      <Route path="/" element={<Home />} />

      <Route
        path="/login"
        element={
          <LoggedOutOnly>
            <Login goTo={goTo} />
          </LoggedOutOnly>
        }
      />
      <Route
        path="/signup"
        element={
          <LoggedOutOnly>
            <SignUp goTo={goTo} />
          </LoggedOutOnly>
        }
      />
      <Route
        path="/forgot-password"
        element={
          <LoggedOutOnly>
            <ForgotPassword goTo={goTo} />
          </LoggedOutOnly>
        }
      />
      <Route path="/reset-password" element={<ResetPassword goTo={goTo} />} />

      <Route
        path="/verification"
        element={
          <RequireUnverified>
            <Verification goTo={goTo} />
          </RequireUnverified>
        }
      />

      <Route
        path="/dashboard"
        element={
          <RequireVerified>
            <Dashboard goTo={goTo} />
          </RequireVerified>
        }
      />
      <Route
        path="/appointments"
        element={
          <RequireVerified>
            <Appointments goTo={goTo} />
          </RequireVerified>
        }
      />
      <Route
        path="/ml-classifier"
        element={
          <RequireVerified>
            <MLClassifier goTo={goTo} />
          </RequireVerified>
        }
      />
      <Route
        path="/groups"
        element={
          <RequireLogin>
            <GroupChat goTo={goTo} />
          </RequireLogin>
        }
      />
      <Route
        path="/profile"
        element={
          <RequireLogin>
            <Profile goTo={goTo} />
          </RequireLogin>
        }
      />
      <Route
        path="/reviews"
        element={
          <RequireVerified>
            <Reviews goTo={goTo} openProfessor={openProfessor} />
          </RequireVerified>
        }
      />
      <Route
        path="/professors/:professorId"
        element={
          <RequireVerified>
            <ProfessorRoute goTo={goTo} />
          </RequireVerified>
        }
      />
      <Route path="/terms" element={<Terms />} />
      <Route path="*" element={<NotFound goTo={goTo} />} />
    </Routes>
  );
}

export default App;
