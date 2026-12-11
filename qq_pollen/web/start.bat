@echo off
rem Startet die Website lokal auf http://localhost:8765/web/ (Fenster offen lassen, Strg+C beendet).
rem Der Server laeuft im Ordner qq_pollen, weil die Seite die App (../ui) und den Film (../brag-output) mitbenutzt.
cd /d "%~dp0.."
start "" http://localhost:8765/web/
py -m http.server 8765
