from urllib.parse import urlsplit,parse_qs

game_modules={
 'bluff':dict(page=BLUFF_PAGE,lobby=bluff_lobby,resume=bluff_resume,invite=bluff_invite,
              presence=bluff_presence,play=bluff_game,member=bluff_member),
 'texas':dict(page=TEXAS_PAGE,lobby=texas_lobby,resume=texas_resume,invite=texas_invite,
              presence=texas_presence,play=texas_game,member=texas_member),
 'dice':dict(page=DICE_PAGE,lobby=dice_lobby,resume=dice_resume,invite=dice_invite,
             presence=dice_presence,play=dice_game,member=dice_member),
 'who':dict(page=WHO_PAGE,lobby=who_lobby,resume=who_resume,invite=who_invite,
            presence=who_presence,play=who_game,member=who_member),
 'relay':dict(page=RELAY_PAGE,lobby=relay_lobby,resume=relay_resume,invite=relay_invite,
              presence=relay_presence,play=relay_game,member=relay_member),
 'draw':dict(page=page,lobby=lobby_rooms,resume=resume_list,invite=invite_to_game,
             presence=draw_presence,play=player_game,member=room_member)
}

def party_page(path):
 params=parse_qs(urlsplit(path).query)
 selected=params.get('game',[''])[0]
 if not selected and params.get('v')==['desk22']:selected='draw'
 return game_modules[selected]['page'] if selected in game_modules else PARTY_HOME
