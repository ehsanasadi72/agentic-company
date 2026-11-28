import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { applyAppearance, readAppearance } from './ui/appearance';
import './style.css';
import './WorkspaceFlow.css';
import './PlatformDesign.css';
import './ui/tokens.css';

document.documentElement.classList.add('agentic-company-ui');
applyAppearance(document.documentElement, readAppearance(() => window.localStorage));

const root=ReactDOM.createRoot(document.getElementById('root')!);
if(new URLSearchParams(window.location.search).has('ux1-sheet')){
  void import('./ui/ComponentSheet').then(({default:ComponentSheet})=>root.render(<React.StrictMode><ComponentSheet/></React.StrictMode>));
}else root.render(<React.StrictMode><App/></React.StrictMode>);
