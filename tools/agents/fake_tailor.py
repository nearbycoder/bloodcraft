#!/usr/bin/env python3
"""A stand-in for a player's agent that draws skins. TAILOR says how it behaves; it spends nothing.
It keeps every prompt in the file TAILOR_LOG, which is also how it knows how often it was asked."""
import os, sys, time, re
ask = sys.stdin.read(); log = os.environ['TAILOR_LOG']; how = os.environ.get('TAILOR', 'good')
n = open(log).read().count('=====ASK=====') if os.path.exists(log) else 0
open(log, 'a').write(f'=====ASK=====\n{ask}\n')
now = ask.rsplit('skin saltwidow', 1)[-1]
RED = 'skin red_coat\nabout a plain figure in a red coat\ncolor coat c02030\ncolor skin d0a080\nfill all skin\nfill chest coat\nfill arms coat\nbox hat on=head at=0,8,0 size=14,3,14 color=coat\n'
WRONG = 'skin red_coat\nabout wrong\ncolor coat nonsense\nfill wing coat\n'
if how == 'slow': open(log + '.pid', 'w').write(str(os.getpid())); time.sleep(60)
elif how == 'fails': sys.exit('no key')
elif how == 'never': print(WRONG)
elif how == 'mends': print(WRONG if n == 0 else RED)
elif how == 'chatty': print('Here is your skin!\n\n```\n' + RED + '```\nI hope you like it.')
elif how == 'junk': sys.stdout.buffer.write(os.urandom(3000))
else: print(RED)
