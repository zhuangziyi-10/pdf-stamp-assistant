from PIL import Image,ImageDraw
im=Image.new('RGBA',(256,256))
d=ImageDraw.Draw(im)
d.rounded_rectangle((2,2,254,254),56,fill='#00756a')
d.ellipse((89,35,167,113),fill='white')
d.rectangle((109,90,147,156),fill='white')
d.rounded_rectangle((48,136,208,183),14,fill='white')
d.rectangle((52,199,204,210),fill='#abefde')
im.save('app/seal.ico',sizes=[(n,n) for n in [16,32,48,64,128,256]])
