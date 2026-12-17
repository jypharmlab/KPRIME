import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Shell from "./layout/Shell";
import About from "./pages/About";
import Account from "./pages/Account";
import Admin from "./pages/admin/Admin";
import Apply from "./pages/Apply";
import Guide from "./pages/Guide";
import Home from "./pages/Home";
import { Login, Setup, Signup } from "./pages/Login";
import { NoticeList, NoticeView } from "./pages/Notices";
import PatientDetail from "./pages/PatientDetail";
import Patients from "./pages/Patients";
import PublicHome from "./pages/PublicHome";
import RecordView from "./pages/RecordView";
import Track from "./pages/Track";
import { CaseEditor, CasesPage, CaseView } from "./services/cases/Cases";
import RequestDetail from "./services/intake/RequestDetail";
import RequestsPage from "./services/intake/RequestsPage";
import RiskPage from "./services/risk/RiskPage";
import { PageHead } from "./ui";

function Missing() {
  return (
    <>
      <PageHead title="없는 화면입니다" />
      <p>
        <Link to="/">홈</Link>
      </p>
    </>
  );
}

function Screens() {
  const { me, failed, refresh } = useAuth();
  const { pathname } = useLocation();
  if (failed) {
    return (
      <div className="fatal" role="alert">
        <p>{failed}</p>
        <button type="button" className="btn" onClick={refresh}>
          다시 시도
        </button>
      </div>
    );
  }
  if (!me) return <div className="fatal">불러오는 중</div>;

  if (!me.user) {
    if (pathname === "/signup") return <Signup />;
    const applicant = me.public_apply && (pathname === "/apply" || pathname === "/track");
    if (!me.public_site && !applicant) return <Login />;
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="*"
          element={
            <Shell>
              <Routes>
                {me.public_site && (
                  <>
                    <Route path="/" element={<PublicHome />} />
                    <Route path="/requests" element={<RequestsPage />} />
                    <Route path="/cases" element={<CasesPage />} />
                    <Route path="/cases/:id" element={<CaseView />} />
                    <Route path="/risk/*" element={<RiskPage />} />
                    <Route path="/notices" element={<NoticeList />} />
                    <Route path="/notices/:id" element={<NoticeView />} />
                    <Route path="/guide" element={<Guide />} />
                    <Route path="/about/*" element={<About />} />
                  </>
                )}
                <Route path="/apply" element={<Apply />} />
                <Route path="/track" element={<Track />} />
                <Route path="*" element={<Missing />} />
              </Routes>
            </Shell>
          }
        />
        {["/patients/*", "/records/*", "/requests/:id", "/cases/new", "/cases/:id/edit", "/account", "/admin/*"].map((path) => (
          <Route key={path} path={path} element={<Login />} />
        ))}
      </Routes>
    );
  }

  if ((me.todo ?? []).length > 0) return <Setup />;

  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/requests" element={<RequestsPage />} />
        <Route path="/requests/:id" element={<RequestDetail />} />
        <Route path="/patients" element={<Patients />} />
        <Route path="/patients/:id" element={<PatientDetail />} />
        <Route path="/records/:id" element={<RecordView />} />
        <Route path="/risk/*" element={<RiskPage />} />
        <Route path="/cases" element={<CasesPage />} />
        <Route path="/cases/new" element={<CaseEditor />} />
        <Route path="/cases/:id" element={<CaseView />} />
        <Route path="/cases/:id/edit" element={<CaseEditor />} />
        <Route path="/notices" element={<NoticeList />} />
        <Route path="/notices/:id" element={<NoticeView />} />
        <Route path="/guide" element={<Guide />} />
        <Route path="/about/*" element={<About />} />
        <Route path="/apply" element={<Apply />} />
        <Route path="/track" element={<Track />} />
        <Route path="/account" element={<Account />} />
        <Route path="/admin/*" element={<Admin />} />
        <Route path="/login" element={<Navigate to="/" replace />} />
        <Route path="/signup" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Missing />} />
      </Routes>
    </Shell>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Screens />
      </AuthProvider>
    </BrowserRouter>
  );
}
