"""Read Windows media controls without collecting track names or browser URLs."""
import asyncio

def app(session):
    try:
        return str(session.source_app_user_model_id or 'Unknown player')
    except Exception:
        return 'Unknown player'

def category(session):
    name=app(session).lower()
    if 'spotify' in name:
        return 'Spotify'
    if any(s in name for s in ('chrome','firefox','edge','brave','opera','vivaldi','chromium','youtube','browser')):
        return 'Browser'
    return 'Other'

def title(session):
    name=app(session)
    if category(session)=='Spotify':
        return 'Spotify'
    for alias in ('Chrome','Edge','Firefox','Brave','Opera','Vivaldi','YouTube','Chromium'):
        if alias.lower() in name.lower():return alias
    return name.split('!')[-1][:48]

def scan(manager,status,target='Auto'):
    try:
        current=manager.get_current_session()
    except Exception:
        current=None
    try:
        sessions=list(manager.get_sessions())
    except Exception:
        if current is None:return [],None,'Windows media scan failed · retrying'
        sessions=[]
    rows=[]
    for s in sessions:
        try:rows.append((s,s.get_playback_info().playback_status))
        except Exception:continue
    if current is not None:
        try:
            state=current.get_playback_info().playback_status
            if state!=status.PLAYING:current=None
            elif not any(app(s)==app(current) and st==state for s,st in rows):
                rows.append((current,state))
        except Exception:current=None
    playing=[s for s,st in rows if st==status.PLAYING]
    eligible=[s for s in playing if target=='Auto' or category(s)==target]
    choice=eligible[0] if len(eligible)==1 else None
    if len(eligible)>1 and current is not None and any(app(s)==app(current) for s in eligible):
        choice=current
    detail=', '.join(title(s)+(' playing' if st==status.PLAYING else ' paused' if st==status.PAUSED else ' idle') for s,st in rows[:5])
    if choice is not None:msg='Selected '+title(choice)+' · '+detail
    elif not rows:msg='No Windows media session · play Spotify or a video on this PC'
    elif not playing:msg='No active playback · '+detail
    elif not eligible:msg='No '+target+' match · choose Auto · '+detail
    else:msg='Multiple players · select one or pause the others · '+detail
    return playing,choice,msg

async def probe():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager, GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
    import winrt.windows.foundation.collections
    import sys
    m=await Manager.request_async()
    return scan(m,Status,sys.argv[1] if len(sys.argv)>1 else 'Auto')[2]

if __name__=='__main__':
    try:print(asyncio.run(probe()))
    except Exception as e:print('Windows media access failed · '+str(e))
