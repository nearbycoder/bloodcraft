# Known issues

What playing has turned up and nobody has fixed yet. Say how to see it, and take a line out when it is fixed. The newest are on top.


## A world hosted from a game window waits for very slow pictures

The world moves on between the host's pictures. With guests it makes up for as much as half a second (`CATCH_UP` in hall.blood), so pictures
slower than that hold everybody up. Seen only with fifteen games sharing one graphics chip, where single pictures took seconds.
`bloodcraft --server` draws nothing and keeps time. Steps: `tools/soak.py 2 3` and `tools/soak.py 2 3 --server` while the graphics chip is busy.
A world that keeps its own time on a thread of its own would end it.
