Hand-edited graphics for the English patch
==========================================

Put your edited file here with the exact name below and rebuild. The build then uses your picture as-is
instead of the generated one. Delete the file to go back to the generated version.

WIN! oval (tutorial win banner)
  file:     win_oval.png
  size:     96 x 48 pixels (or 384 x 192 if you edit the 4x preview; every 4th pixel is read)
  colours:  win_oval_palette.txt (16 colours). Index 0 / magenta #FF00FF = transparent.
  start from: win_oval_current.png (what the patch draws now) or win_oval_original_jp.png (the Japanese art).
  The picture is the oval as it appears on screen: the top 32 rows and the bottom 16 rows are separate sprites
  in the game, but you can draw across them freely.

Bolshack Class sign (classroom)
  file:     sign.png
  size:     56 x 24 pixels (or 224 x 96 at 4x). This is the screen area x 96-152, y 0-24: the scroll plus a bit of
            the wall around it.
  colours:  sign_palette.txt (palette 8 of the classroom, 16 colours). Magenta #FF00FF = index 0.
  start from: sign_current.png or sign_original_jp.png.

Rules for both
  - Use only the listed colours (an indexed PNG with the same palette is easiest; RGB works too, other colours
    are changed to the nearest listed colour and the build log says how many).
  - Keep the size exactly as listed.
  - Any paint program that saves PNG works (Aseprite, GIMP, Paint.NET, even MS Paint).
