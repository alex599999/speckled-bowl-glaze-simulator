// picture preview writer (Mac ImageIO)
#pragma once
#include <CoreGraphics/CoreGraphics.h>
#include <ImageIO/ImageIO.h>
static void png(const char*p,int w,int h,int ch,const uint8_t*b){ // ch 1 or 3
  size_t n=(size_t)w*h*4;uint8_t*q=malloc(n);for(size_t i=0;i<(size_t)w*h;i++)for(int k=0;k<4;k++)q[i*4+k]=k==3?255:b[i*ch+(ch==1?0:k)];
  CGColorSpaceRef cs=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);CGContextRef c=CGBitmapContextCreate(q,w,h,8,w*4,cs,kCGImageAlphaNoneSkipLast);CGImageRef im=CGBitmapContextCreateImage(c);
  CFStringRef s=CFStringCreateWithCString(0,p,kCFStringEncodingUTF8);CFURLRef u=CFURLCreateWithFileSystemPath(0,s,kCFURLPOSIXPathStyle,0);CGImageDestinationRef d=CGImageDestinationCreateWithURL(u,CFSTR("public.png"),1,0);CGImageDestinationAddImage(d,im,0);CGImageDestinationFinalize(d);
  CFRelease(d);CFRelease(u);CFRelease(s);CGImageRelease(im);CGContextRelease(c);CGColorSpaceRelease(cs);free(q);}
