#!/usr/bin/env python3
"""Install or update a per-user Ubuntu desktop service; never opens a window."""
import argparse,getpass,ipaddress,json,os,secrets,shutil,socket,subprocess,tempfile
from pathlib import Path
PROJECT='lan-pong'
ENTRY='pong.py'
VERSION='v1'
PORT=8770
FILES=['pong.py', 'engine.py', 'protocol.py', 'view.py', 'index.html']
FOLDERS=['assets']

def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        json.dump(value,f,ensure_ascii=False);temporary=Path(f.name)
    temporary.chmod(0o600);temporary.replace(path)

def main():
    parser=argparse.ArgumentParser(description='Install '+PROJECT+' for the current desktop user')
    parser.add_argument('--local-ip',help='IPv4 address of this computer')
    parser.add_argument('--peer-ip',help='IPv4 address of the paired computer')
    parser.add_argument('--name',help='Display name, 1–24 characters')
    parser.add_argument('--key-file',type=Path,help='Read shared key from a local file instead of a hidden prompt')
    parser.add_argument('--no-start',action='store_true',help='Install files without invoking systemctl')
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;home=Path.home()
    config_path=home/'.config'/PROJECT/'config.json'
    old=json.loads(config_path.read_text()) if config_path.exists() else {}
    local=args.local_ip or old.get('local_ip') or input('This computer IPv4: ').strip()
    peer=args.peer_ip or old.get('peer_ip') or input('Other computer IPv4: ').strip()
    for value in (local,peer):
        ip=ipaddress.IPv4Address(value)
        if ip.is_unspecified or ip.is_multicast or ip.is_loopback or ip.is_link_local or ip.is_reserved:parser.error('Use a valid unicast LAN IPv4 address')
    if local==peer:parser.error('The two computers must have different addresses')
    key=args.key_file.read_text().strip() if args.key_file else old.get('key')
    if not key:key=getpass.getpass('Shared key (same on both computers, at least 16 characters): ')
    if len(key)<16:parser.error('Shared key must be at least 16 characters')
    profile_path=home/'.config/lan-chat/profile.json'
    profile=json.loads(profile_path.read_text()) if PROJECT=='lan-chat' and profile_path.exists() else {}
    name=args.name or old.get('name') or profile.get('display_name') or 'Player'
    if not 1<=len(name)<=24 or any(ord(ch)<32 or ord(ch)==127 for ch in name):parser.error('Name must contain 1–24 characters without control characters')
    atomic_json(config_path,dict(local_ip=local,peer_ip=peer,key=key,name=name))
    if PROJECT=='lan-chat':atomic_json(home/'.config/lan-chat/profile.json',{'display_name':name})
    dest=home/'.local/share'/PROJECT/VERSION;dest.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        if (source/name).resolve()!=(dest/name).resolve():shutil.copy2(source/name,dest/name)
    for name in FOLDERS:
        if (source/name).resolve()!=(dest/name).resolve():shutil.copytree(source/name,dest/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    units=home/'.config/systemd/user';units.mkdir(parents=True,exist_ok=True)
    service=PROJECT+'.service'
    (units/service).write_text('[Unit]\nDescription='+PROJECT+' desktop background service\nAfter=graphical-session.target network.target\nPartOf=graphical-session.target\n[Service]\nType=simple\nExecStart=/usr/bin/python3 %h/.local/share/'+PROJECT+'/'+VERSION+'/'+ENTRY+'\nEnvironment=DBUS_SESSION_BUS_ADDRESS=unix:path=%t/bus\nEnvironment=GDK_BACKEND=x11\nRestart=on-failure\nRestartSec=3\nTimeoutStopSec=5\nUMask=0077\n[Install]\nWantedBy=default.target\n')
    apps=home/'.local/share/applications';apps.mkdir(parents=True,exist_ok=True)
    (apps/(PROJECT+'.desktop')).write_text('[Desktop Entry]\nType=Application\nName='+PROJECT.replace('-',' ').title()+'\nExec=xdg-open http://localhost:'+str(PORT)+'/\nIcon='+('applications-games' if PROJECT=='lan-pong' else 'mail-message-new')+'\nTerminal=false\nCategories='+('Game;' if PROJECT=='lan-pong' else 'Network;Chat;')+'\n')
    if not args.no_start:
        subprocess.run(['systemctl','--user','daemon-reload'],check=True)
        subprocess.run(['systemctl','--user','enable',service],check=True)
        subprocess.run(['systemctl','--user','restart',service],check=True)
        subprocess.run(['systemctl','--user','is-active',service],check=True)
    print('Installed '+PROJECT+'; open http://localhost:'+str(PORT)+'/ when ready.')
    print('Configuration saved privately to '+str(config_path))
if __name__=='__main__':main()
