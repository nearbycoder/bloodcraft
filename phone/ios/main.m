// The start of the app on iOS: SDL sets the screen up and then calls the game. And the phone's own way to shake.
#define SDL_MAIN_HANDLED
#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#import <UIKit/UIKit.h>
extern int SDL_main(int count, char **words); // the game, in phone.blood
extern void (*hs_buzzer)(int32_t ms, float strength); // in game/native/life.c
static void buzz(int32_t ms, float strength) {
  // iPhones know taps and no lengths, so a long shake is a heavy tap. The game runs on the first thread, as this must.
  static UIImpactFeedbackGenerator *light, *heavy;
  if (!light) { light = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleLight]; heavy = [[UIImpactFeedbackGenerator alloc] initWithStyle:UIImpactFeedbackStyleHeavy]; }
  [(ms > 40 ? heavy : light) impactOccurredWithIntensity:strength < 0 ? 0 : strength > 1 ? 1 : strength];
}
extern int32_t (*hy_heat)(void); // in native/phone.c
static int32_t heat(void) { static const int32_t as[4] = {0, 2, 3, 4}; NSProcessInfoThermalState s = NSProcessInfo.processInfo.thermalState; return s >= 0 && s < 4 ? as[s] : -1; }
int main(int count, char **words) { hs_buzzer = buzz; hy_heat = heat; return SDL_RunApp(count, words, SDL_main, NULL); }
