import { Component, type ReactNode } from "react";

export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="fatal" role="alert">
        <p>화면을 표시하는 중 문제가 발생했습니다. 입력한 내용은 저장되지 않았습니다.</p>
        <button type="button" className="btn" onClick={() => window.location.reload()}>
          새로고침
        </button>
      </div>
    );
  }
}
