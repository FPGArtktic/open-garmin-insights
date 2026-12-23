# Working without the internet

The application can run on a computer that never connects to the internet, or
on one where you would simply rather nothing left. This chapter explains what
changes when it does, and how to install it on a computer with no connection.

## What offline mode is

**Offline mode** is a switch. While it is on, the application makes **no
connection to anything outside your computer**: not to Garmin, not to Open Food
Facts, not to any online assistant. It does not merely stop trying when a
connection fails; it never starts one.

Everything you have already recorded stays exactly where it is, and every screen
still opens.

## Switching it on

1. Open **Settings** from the list on the left.
2. Find the panel called **Offline mode** and switch it on.

   *The word **Offline** appears at the top of every screen, and stays there
   while the switch is on.*

The change takes effect at once and is remembered the next time the application
starts. Switching it off again works the same way.

If you start the application with the command described in
[Installing the application](installation.md), you can also add `--offline` to
it:

```
open-garmin-insights --offline
```

That applies to that one start only, and is forgotten afterwards. The switch in
Settings is the one that is remembered.

## What still works

- Every screen, every chart and every figure already in the database.
- [Uploading files from your watch](upload.md), including letting the
  application read the watch's folder for you. A USB cable is not an internet
  connection.
- The nutrition diary with your own products and recipes, and the product
  catalogue if you imported one: see
  [The nutrition diary](nutrition.md#finding-products-without-the-internet-the-product-catalogue).
- Body weight, entered by hand.
- [Backups](backup.md) and the [export to CSV or JSON](export.md).
- The assistant, with a model running on this computer (see below).
- This guide, which is part of the application.

## What is hidden, and why

These are **removed from the screen** while offline mode is on, rather than
left there to fail when pressed:

- Signing in to Garmin and syncing. The Data screen says that offline mode is
  on instead.
- Looking a product up in Open Food Facts, by barcode or by name.
- Claude as the assistant, because Claude is a service on the internet.

**Offline mode controls this application, not the rest of your computer.** If
your backup folder is a folder that OneDrive, Google Drive or Dropbox copies to
the internet, that program still uploads the backups the application writes
there. And a program you connected over MCP (see
[Connecting another program](mcp.md)) decides for itself where what it reads
goes.

## The assistant without the internet

Offline mode allows a model running on **this computer** and nothing else. An
address on another machine, even one in your own home, is refused. How to set
one up is in [Settings](settings.md#choosing-a-model-for-the-assistant).

Nothing else in the application needs a model: without one, the Assistant screen
says no model is set up, and everything else carries on.

## Installing on a computer with no internet

The simplest way is **the ready-made file** described in
[Installing the application](installation.md). It is one file that holds
everything the application needs, so:

1. On a computer that has internet, download the file for the operating system
   of the computer it is for.
2. Copy it to the offline computer, for example on a USB stick.
3. Double-click it there.

   *Your browser opens, exactly as described in
   [Starting it for the first time](first-start.md).*

The file needs no internet to start, ever. Switch on offline mode as described
above, so the application does not try to reach Garmin or Open Food Facts.

There is also a way for people who use a terminal, which installs from a folder
of files prepared on a connected computer. It is described in the project's
README, under "Installing without an internet connection".

## How we check that nothing leaves

This is tested rather than promised. A test starts the application in offline
mode with data in it, opens every screen one by one, and records every
connection the application's own code tries to make to anything outside the
computer, and every page the browser loads from anywhere other than the
application. (Two parts written in other languages, the database and the
library that talks to Garmin, are kept from the network in other ways, and
other tests check those.) Both
lists must stay empty. It then asks for each thing offline mode exists to
refuse -- Garmin, Open Food Facts, a model on another machine -- and checks that
each was refused.
