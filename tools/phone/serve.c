// Runs the app's own library as a dedicated server from a shell on the phone, so a try-out has something to join there.
//   LD_LIBRARY_PATH=. BLOODCRAFT_HOME=home BLOODCRAFT_OPTIONS="--server --port 25077 --world far" ./serve
#include <stdlib.h>
int SDL_main(int count, char **words);
int main(int count, char **words) { setenv("BLOODCRAFT_NO_SCREEN", "1", 1); return SDL_main(count, words); }
