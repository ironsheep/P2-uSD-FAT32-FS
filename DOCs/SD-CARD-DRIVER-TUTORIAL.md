# SD Card Driver — Tutorial

*micro_sd_fat32_fs.spin2*

**A practical guide to FAT32 file operations on the Parallax Propeller 2**

This tutorial shows how to perform common filesystem operations using the SD card driver. If you're familiar with standard FAT32 APIs (FatFs, POSIX file I/O), this guide maps those concepts to our driver's interface.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Handle-Based File API](#handle-based-file-api)
3. [Mounting the Card](#mounting-the-card)
4. [Working with Directories](#working-with-directories)
5. [Searching for Files](#searching-for-files)
6. [Reading Files](#reading-files)
7. [Writing Files](#writing-files)
8. [Seeking and Random Access](#seeking-and-random-access)
9. [File Information](#file-information)
10. [File Management](#file-management)
11. [Multi-Cog Access](#multi-cog-access)
12. [Non-Blocking (Async) File I/O](#non-blocking-async-file-io)
13. [File Defragmentation](#file-defragmentation)
14. [Error Handling](#error-handling)
15. [Complete Examples](#complete-examples)
16. [Example Programs](#example-programs)
17. [Architecture Notes](#architecture-notes)
18. [API Quick Reference](#api-quick-reference)
19. [Conditional API Modules](#conditional-api-modules)

---

## Quick Start

```spin2
OBJ
  sd : "micro_sd_fat32_fs"

CON
  ' SD card pins - offsets from 8-pin header base pin
  SD_BASE = 56                        ' P2 Edge Module default
  SD_SCK  = SD_BASE + 5              ' Serial Clock
  SD_CS   = SD_BASE + 4              ' Chip Select
  SD_MOSI = SD_BASE + 3              ' Master Out, Slave In
  SD_MISO = SD_BASE + 2              ' Master In, Slave Out

PUB main() | handle, buf[128], bytes_read
  ' Mount the card
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    debug("Mount failed!")
    return

  ' Open file for reading (handle-based API)
  handle := sd.openFileRead(string("TEST.TXT"))
  if handle >= 0
    bytes_read := sd.readHandle(handle, @buf, 512)
    sd.closeFileHandle(handle)
    debug("Read ", udec(bytes_read), " bytes")

  ' Clean shutdown
  sd.unmount()
```

---

## Handle-Based File API

The driver uses a handle-based file API that supports **multiple files and directories open simultaneously** (default 6 handles, user-configurable via `MAX_OPEN_FILES`). This enables use cases like:
- Reading a configuration file while writing a log
- Copying data between files
- Comparing file contents

### Key Concepts

**File Handles:** Each open file returns a handle: a non-negative value on success, a negative error code on failure. Use this handle for all subsequent operations on that file. Treat the value as opaque — only its sign is meaningful. It is not a small index (do not use it to index your own arrays), and a closed handle stays closed: every method refuses it with `E_INVALID_HANDLE`, even after the driver has given its pool slot to another open.

**Single-Writer Policy:** Only one write handle per file is allowed. Different files can be open for writing simultaneously.

**Handle Type Enforcement:** `writeHandle()` on a read-only handle returns `E_WRONG_HANDLE_KIND` (-93) and the handle stays open — you must open the file with `openFileWrite()` or `createFileNew()` to write. Reading from a write handle is permitted (useful for verify-after-write patterns). A directory handle given to a file method, or a file handle given to a directory method, returns `E_WRONG_HANDLE_KIND` (-93) and the handle stays open.

**Readers and a writer on one file:** a read handle sees the size and the bytes a writer on the same file has synced or closed, and nothing the writer has not yet flushed. A file with any handle open cannot be deleted, renamed or moved (`E_FILE_OPEN`).

**Singleton Architecture:** The driver uses a singleton pattern - all OBJ instances share the same worker cog. Calling `stop()` from any instance affects all instances.

### Filename Format

The driver uses **8.3 short filenames** (up to 8 characters, a dot, and a 3-character extension). Names are case-insensitive — `"DATA.TXT"`, `"data.txt"`, and `"Data.Txt"` all refer to the same file. Long filenames (LFN) are not supported.

A create or a rename never shortens a name to fit. `createFileNew()`, `newDirectory()`, `createFileContiguous()` and `rename()` return `E_INVALID_PARAM` (-94), and write nothing, for a name with more than 8 characters before the dot, more than 3 after it, a second dot, a character below `$20`, one of `"` `*` `+` `,` `/` `:` `;` `<` `=` `>` `?` `[` `\` `]` `|`, or a space or a dot as its first character. `datalogger01.csv` is refused; name the file `DATALOG1.CSV`. Looking up a name that is not an 8.3 name (`openFileRead()`, `openFileWrite()`, `changeDirectory()`, `deleteFile()`, `moveFile()`) returns `E_FILE_NOT_FOUND`, because no entry can carry it.

A new file has no cluster: `createFileNew()` leaves its entry at first cluster 0 and size 0, and the first `writeHandle()` allocates the first cluster. A full volume therefore reports `E_DISK_FULL` from the write, not from the create.

When a PC has written a long name for a file, its long-name entries sit before the short entry. `deleteFile()`, `rename()` and `moveFile()` mark them deleted with the short entry. The driver itself writes only short names, so a renamed file keeps only its new short name.

### Opening Files

```spin2
' Open for reading (returns handle or negative error code)
handle := sd.openFileRead(string("DATA.TXT"))
if handle < 0
  debug("Open failed, error: ", sdec(handle))

' Open for writing (existing file, appends — positions at end of file)
handle := sd.openFileWrite(string("OUTPUT.TXT"))

' Create new file for writing (fails if file already exists)
handle := sd.createFileNew(string("NEWFILE.TXT"))
```

### Reading/Writing with Handles

```spin2
' Read using handle
bytes_read := sd.readHandle(handle, @buffer, count)

' Write using handle
bytes_written := sd.writeHandle(handle, @buffer, count)
```

### Closing Files

```spin2
' Close specific handle
sd.closeFileHandle(handle)

' Sync all open handles without closing
sd.syncAllHandles()
```

### File Operations with Handles

```spin2
' Get file size
size := sd.fileSizeHandle(handle)

' Get current position
pos := sd.tellHandle(handle)

' Check for end of file
if sd.eofHandle(handle)
  debug("At end of file")

' Seek to position
sd.seekHandle(handle, position)

' Flush writes without closing
sd.syncHandle(handle)
```

### Multi-File Example

```spin2
PUB copyFile(src_name, dest_name) | src_h, dest_h, buf[128], bytes
  ' Open source for reading
  src_h := sd.openFileRead(src_name)
  if src_h < 0
    return false

  ' Create destination for writing
  dest_h := sd.createFileNew(dest_name)
  if dest_h < 0
    sd.closeFileHandle(src_h)
    return false

  ' Copy in chunks. `<= 0` stops on both endings: 0 is a clean end of file,
  ' negative is a failure that transferred nothing.
  repeat
    bytes := sd.readHandle(src_h, @buf, 512)
    if bytes <= 0
      quit
    sd.writeHandle(dest_h, @buf, bytes)

  ' Clean up both files
  sd.closeFileHandle(src_h)
  sd.closeFileHandle(dest_h)
  return true
```

### Handle Error Codes

| Code | Constant | Description |
|------|----------|-------------|
| -90 | `E_TOO_MANY_FILES` | All file handles in use |
| -91 | `E_INVALID_HANDLE` | Not a live handle: out of range, never issued, closed, or stale |
| -92 | `E_FILE_ALREADY_OPEN` | File already open (same path) |
| -93 | `E_WRONG_HANDLE_KIND` | A live handle of the wrong kind for this operation: a directory handle given to a file method, a file handle given to a directory method, or `writeHandle()` on a handle opened for reading. The handle stays open. `E_NOT_A_DIR_HANDLE` is the former name, kept as an alias |

---

## Mounting the Card

### Concept

Before any filesystem operations, you must mount the card. This initializes the SPI interface, reads the boot sector, and locates the FAT and root directory.

### API

```spin2
PUB mount(_cs, _mosi, _miso, _sck) : result
```

**Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `_cs` | pin number | Chip Select (directly wired to SD card CS) |
| `_mosi` | pin number | Master Out, Slave In (data to card) |
| `_miso` | pin number | Master In, Slave Out (data from card) |
| `_sck` | pin number | Serial Clock |

**Returns:** `true` on success, `false` on failure

**Example:**
```spin2
CON
  SD_BASE = 56                        ' P2 Edge Module default
  SD_SCK  = SD_BASE + 5
  SD_CS   = SD_BASE + 4
  SD_MOSI = SD_BASE + 3
  SD_MISO = SD_BASE + 2

PUB setup()
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) == sd.SUCCESS
    debug("Card mounted successfully")
    debug("Volume: ", zstr(sd.volumeLabel()))
  else
    debug("Mount failed, error: ", sdec(sd.error()))
```

### Using a Different 8-Pin Header Group

The microSD add-on board works on any P2 8-pin header group — not just the default P2 Edge Module pins. Simply change `SD_BASE` to match your wiring:

| Header Group | SD_BASE | CS | MOSI | MISO | SCK |
|---|---|---|---|---|---|
| P0–P7 | 0 | P4 | P3 | P2 | P5 |
| P8–P15 | 8 | P12 | P11 | P10 | P13 |
| P16–P23 | 16 | P20 | P19 | P18 | P21 |
| P24–P31 | 24 | P28 | P27 | P26 | P29 |
| P32–P39 | 32 | P36 | P35 | P34 | P37 |
| P40–P47 | 40 | P44 | P43 | P42 | P45 |
| P48–P55 | 48 | P52 | P51 | P50 | P53 |

**Example — External Header on P16–P23:**

```spin2
CON
  SD_BASE = 16                        ' External header (P16-P23 group)
  SD_SCK  = SD_BASE + 5              ' P21
  SD_CS   = SD_BASE + 4              ' P20
  SD_MOSI = SD_BASE + 3              ' P19
  SD_MISO = SD_BASE + 2              ' P18
```

> **Note:** The P2 Edge Module's built-in SD slot is hard-wired to the P56–P63 group.
> External headers use longer PCB traces, which may limit maximum reliable SPI speed
> compared to the on-board slot. The driver defaults to 25 MHz SPI which works on all
> tested configurations.

### Unmounting

Always unmount cleanly to ensure data integrity:

```spin2
sd.unmount()
```

This flushes any pending writes and writes the FSInfo sector with the current free cluster count when the count or the next-free hint changed. A volume that an earlier session left marked in use mounts with an unknown count and stays flagged until fsck repairs it, so its FSInfo count is written only after a scan has completed in the session (`freeSpaceExact()`, or `freeSpace()` while the count is unknown).

---

## Working with Directories

### Concept

The driver maintains a "current working directory" (CWD) **per cog** -- each P2 cog has its own independent CWD. This means cog A can navigate to `/LOGS` while cog B works in `/DATA` without interference. You navigate the directory tree by changing directories, and can use absolute paths (starting with `/`) or relative paths.

### Changing the Current Directory

```spin2
PUB changeDirectory(name_ptr) : result
```

**Examples:**
```spin2
' Navigate to a subdirectory
sd.changeDirectory(string("LOGS"))

' Navigate to root
sd.changeDirectory(string("/"))

' Navigate using absolute path
sd.changeDirectory(string("/DATA/2026/JAN"))

' Navigate up one level (to parent)
sd.changeDirectory(string(".."))
```

### Creating a New Directory

```spin2
PUB newDirectory(name_ptr) : result
```

**Example:**
```spin2
' Create a new directory in current location
if sd.newDirectory(string("BACKUP")) == sd.SUCCESS
  debug("Directory created")
else
  debug("Failed - may already exist")
```

### Enumerating Directory Contents

```spin2
PUB readDirectory(entry) : result
```

This function iterates through entries in the current directory. Call it with entry index 0, 1, 2, etc. to get successive entries. Returns a pointer to the calling cog's own 32-byte copy of the entry, or 0 when no more entries exist.

**What a listing returns:** entries come in directory order, the order they are stored on the card. Deleted entries, long-name (LFN) entries and hidden, system and volume-label entries are skipped. Every other entry is returned, including the `.` and `..` entries that a subdirectory holds (the root has neither), so a loop that lists a subdirectory sees them too. `readDirectoryHandle()` (below) lists the same entries in the same order.

**Getting Entry Information:**

After `readDirectory()` returns successfully, use these methods:

| Method | Returns | Description |
|--------|---------|-------------|
| `fileName()` | string pointer | 8.3 formatted filename |
| `fileSize()` | long | Size in bytes (0 for directories) |
| `attributes()` | byte | Attribute flags (see below) |

> **Important:** Each cog has its own copy of the entry, so another cog's calls never change what `fileName()`, `attributes()` and `fileSize()` report to this one. The copy is replaced by this cog's next successful `readDirectory()`, `readDirectoryHandle()`, `openFileRead()`, `openFileWrite()`, `createFileNew()` or `createFileContiguous()`, and cleared by `unmount()`; no other call changes it. If you need to keep a filename, copy it with `bytemove()` before reading the next entry.

**Attribute Flags:**
| Value | Meaning |
|-------|---------|
| `$01` | Read-only |
| `$02` | Hidden |
| `$04` | System |
| `$08` | Volume label |
| `$10` | Directory |
| `$20` | Archive |

**Example - List All Files in Current Directory:**
```spin2
PUB listDirectory() | entry_num, p_entry
  entry_num := 0
  repeat
    p_entry := sd.readDirectory(entry_num)
    if p_entry == 0
      quit                                    ' No more entries

    ' Check if it's a directory or file
    if sd.attributes() & $10
      debug("[DIR]  ", zstr(sd.fileName()))
    else
      debug("[FILE] ", zstr(sd.fileName()), " (", udec(sd.fileSize()), " bytes)")

    entry_num++
```

### Handle-Based Directory Enumeration

For more advanced use cases, the driver provides handle-based directory enumeration. This lets you enumerate a specific directory **without changing your CWD**, and supports concurrent enumeration from multiple cogs: each handle has its own place in its directory, and each cog gets its own copy of every entry it is handed, made before the call returns.

```spin2
PUB openDirectory(p_path) : handle
PUB readDirectoryHandle(handle) : p_entry
PUB closeDirectoryHandle(handle) : status
```

Directory handles share the same pool as file handles (`MAX_OPEN_FILES` total). Pass `"."` or `""` to enumerate the calling cog's CWD, or any path to enumerate a specific directory.

`openDirectory()` returns a negative code on failure: `E_FILE_NOT_FOUND`, `E_NOT_A_DIR`, `E_TOO_MANY_FILES`, `E_BAD_CHAIN` (the directory's entry or chain is not one the volume can have) or a card-level code. `readDirectoryHandle()` returns `0` at the end of the directory and on a failed read; `error()` tells them apart: `E_FILE_NOT_FOUND` is the clean end, and it stays the answer on every later call on that handle. Anything else is the read's own code or `E_BAD_CHAIN`.

**Example - List a Specific Directory Without Changing CWD:**
```spin2
PUB listPath(p_path) | dh, p_entry
  dh := sd.openDirectory(p_path)
  if dh < 0
    debug("Cannot open directory: error ", sdec(dh))
    return

  repeat
    p_entry := sd.readDirectoryHandle(dh)
    if p_entry == 0
      quit                                    ' End of directory

    if sd.attributes() & $10
      debug("[DIR]  ", zstr(sd.fileName()))
    else
      debug("[FILE] ", zstr(sd.fileName()), " (", udec(sd.fileSize()), " bytes)")

  sd.closeDirectoryHandle(dh)
```

**When to use which:**
| Approach | Use when... |
|----------|-------------|
| `readDirectory(index)` | Simple enumeration of current directory |
| `openDirectory()` + `readDirectoryHandle()` | Enumerating a different directory without changing CWD, or concurrent enumeration from multiple cogs |

---

## Searching for Files

### Concept

Unlike some APIs that provide a separate search function, our driver combines searching with opening. When you call `openFileRead()` with a path, the driver walks the directory tree to find the file.

### Search for a File in Current Directory

```spin2
handle := sd.openFileRead(string("CONFIG.TXT"))
if handle >= 0
  ' File found and opened
  sd.closeFileHandle(handle)
else
  debug("File not found")
```

### Search Using Full Path

The driver supports absolute paths starting with `/`:

```spin2
' Search from root, regardless of current directory
handle := sd.openFileRead(string("/SETTINGS/USER.CFG"))
if handle >= 0
  ' Found it
  sd.closeFileHandle(handle)
```

### Check if Directory Exists

```spin2
if sd.changeDirectory(string("LOGS")) == sd.SUCCESS
  debug("LOGS directory exists")
  sd.changeDirectory(string(".."))          ' Go back up
else
  debug("LOGS directory not found")
```

---

## Reading Files

### Concept

File reading is byte-oriented. You provide a buffer and a count, and the driver returns however many bytes were actually read. The driver handles all the cluster chain following, sector boundary crossing, and buffering internally.

### Opening a File for Reading

```spin2
handle := sd.openFileRead(string("DATA.TXT"))
if handle < 0
  debug("Open failed")
  return
```

### Reading Data

```spin2
PUB readHandle(handle, p_buffer, count) : bytes_read
```

**Parameters:**
| Parameter | Description |
|-----------|-------------|
| `handle` | File handle from openFileRead() |
| `p_buffer` | Pointer to your receive buffer |
| `count` | Maximum bytes to read |

**Returns:** Actual number of bytes read. A negative value means *nothing* was transferred,
so `0` means a genuine end of file and nothing else — both `repeat while n > 0` and
`repeat until n == 0` stop for the right reason.

**A POSITIVE short count has two possible meanings.** It is the normal end-of-file signal,
and it is also what you get when the card fails part-way through a transfer — both are a
positive number smaller than `count`, so the return value alone cannot tell them apart.
`handleError(handle)` does: it reports `SUCCESS` after a clean end of file, and the
specific error otherwise.

```spin2
  bytes_this_read := sd.readHandle(handle, @chunk, CHUNK_SIZE)
  if bytes_this_read < CHUNK_SIZE
    if sd.handleError(handle) <> 0
      debug("Read failed part-way: ", sdec(sd.handleError(handle)))
      quit                                      ' A truncated file, not a complete one
```

Reading `handleError()` does not clear it — the next read or write on that handle
overwrites it, the same rule `error()` follows. Read it before you close the handle;
closing returns the slot to the pool and clears it.

### Reading Examples

**Read Entire Small File:**
```spin2
VAR
  byte buffer[512]

PUB readSmallFile() | handle, size
  handle := sd.openFileRead(string("MESSAGE.TXT"))
  if handle < 0
    return

  size := sd.fileSizeHandle(handle)
  sd.readHandle(handle, @buffer, size)
  buffer[size] := 0                           ' Null-terminate for string use
  debug(zstr(@buffer))
  sd.closeFileHandle(handle)
```

**Read Large File in Chunks:**
```spin2
CON
  CHUNK_SIZE = 512

VAR
  byte chunk[CHUNK_SIZE]

PUB readLargeFile() | handle, total_read, bytes_this_read
  handle := sd.openFileRead(string("BIGFILE.DAT"))
  if handle < 0
    return

  total_read := 0
  repeat
    bytes_this_read := sd.readHandle(handle, @chunk, CHUNK_SIZE)
    if bytes_this_read <= 0
      quit                                    ' 0 = end of file, negative = read failed

    ' Process chunk here...
    processData(@chunk, bytes_this_read)

    total_read += bytes_this_read

  debug("Total bytes read: ", udec(total_read))
  sd.closeFileHandle(handle)
```

---

## Writing Files

### Concept

Writing works similarly to reading. For new files, use `createFileNew()` which creates the file and returns a handle for writing. For existing files, use `openFileWrite()`. An empty (0-byte) file whose entry names a cluster of the volume, which some systems leave or preallocate, opens as an empty file. The chain that entry named stays allocated, because the driver cannot prove it belongs to no other file; `SD_FAT32_fsck` reclaims it if no file names it.

### Creating a New File

```spin2
handle := sd.createFileNew(string("NEWFILE.TXT"))
if handle < 0
  debug("Could not create file")
  return
```

### Writing Data

```spin2
PUB writeHandle(handle, p_buffer, count) : bytes_written
```

**Parameters:**
| Parameter | Description |
|-----------|-------------|
| `handle` | File handle from createFileNew() or openFileWrite() |
| `p_buffer` | Pointer to data to write |
| `count` | Number of bytes to write |

**Returns:** Number of bytes written. A negative value means *nothing* was accepted. Once
any byte has been accepted, a failure returns the **partial count** instead — so you always
know how much of the file is valid — and `handleError(handle)` tells you why it stopped:
`E_IO_ERROR` for a card failure, `E_DISK_FULL` when the volume filled up, `E_BAD_CHAIN` if
the file's cluster chain is inconsistent. Check it whenever the count is short:

```spin2
  written := sd.writeHandle(handle, @record, RECORD_SIZE)
  if written < RECORD_SIZE
    debug("Only ", udec(written), " bytes stored: ", sdec(sd.handleError(handle)))
```

### Writing Examples

**Create and Write a Small File:**
```spin2
PUB createTextFile() | handle
  handle := sd.createFileNew(string("HELLO.TXT"))
  if handle >= 0
    sd.writeHandle(handle, string("Hello, World!"), 13)
    sd.closeFileHandle(handle)
    debug("File created successfully")
  else
    debug("Could not create file")
```

**Write Binary Data:**
```spin2
VAR
  long sensor_data[100]

PUB saveSensorData() | handle
  handle := sd.createFileNew(string("SENSOR.DAT"))
  if handle >= 0
    sd.writeHandle(handle, @sensor_data, 100 * 4)   ' 100 longs = 400 bytes
    sd.closeFileHandle(handle)
```

**Write Large Data in Chunks:**
```spin2
PUB writeLargeData(p_data, total_bytes) | handle, offset, chunk_size
  handle := sd.createFileNew(string("DUMP.BIN"))
  if handle < 0
    return false

  offset := 0
  repeat while offset < total_bytes
    chunk_size := (total_bytes - offset) <# 512
    sd.writeHandle(handle, p_data + offset, chunk_size)
    offset += chunk_size

  sd.closeFileHandle(handle)
  return true
```

### Flushing Data Without Closing

Use `syncHandle()` to flush pending writes without closing the file:

```spin2
PUB longRunningWrite() | handle, idx
  handle := sd.createFileNew(string("DATA.LOG"))
  if handle < 0
    return

  repeat idx from 0 to 999
    sd.writeHandle(handle, @data_point, DATA_SIZE)

    ' Checkpoint every 100 entries
    if idx // 100 == 99
      sd.syncHandle(handle)

  sd.closeFileHandle(handle)
```

### When the Driver Flushes For You

If you write and then simply stop, the driver notices the card has been idle for 200ms and
flushes your dirty buffers on its own. For an application that writes without explicit
syncs, **this is the path the data actually takes**.

That flush is started by the worker cog itself, so there is no call of yours for it to fail
on. If it fails, nothing you call afterward will tell you: the data never reached the card,
and every subsequent operation still reports success. `lastFlushError()` is how you find
out, and a long-running writer should poll it:

```spin2
  repeat idx from 0 to 999
    sd.writeHandle(handle, @data_point, DATA_SIZE)

    if idx // 100 == 99
      if sd.lastFlushError() <> 0
        debug("Background flush failed: ", sdec(sd.lastFlushError()))
        sd.clearFlushError()
        sd.syncHandle(handle)               ' The data is still buffered -- try again explicitly
```

It keeps the **first** failure, not the most recent — flushes run on a timer, so a later
clean one would otherwise erase the report before you looked. Reading does not clear it;
call `clearFlushError()` once you have handled it. And a failed flush leaves the handle
dirty, so the data is still in the driver's buffer: `syncHandle()` or `closeFileHandle()`
can still get it to the card once the cause is resolved.

A flush cut short because one of your commands arrived is not a failure and is not
reported — the buffers stay dirty and the next idle window picks them up.

---

## Seeking and Random Access

### Concept

The driver maintains a file position that advances automatically with each read/write. You can change this position with `seekHandle()`.

### Seek to Position

```spin2
PUB seekHandle(handle, position) : result
```

**Parameters:**
| Parameter | Description |
|-----------|-------------|
| `handle` | File handle |
| `position` | Byte offset from start of file, unsigned, 0 to the file's size |

**Returns:** `SUCCESS` (0) on success, or a negative error code: `E_END_OF_FILE` if the position is beyond the end of the file, `E_BAD_CHAIN` if the file's cluster chain links to a cluster the volume cannot have or ends before a position inside the file's size, `E_WRONG_HANDLE_KIND` for a directory handle, `E_INVALID_HANDLE` for a handle that is not a live handle, or a card-level code if a FAT or data sector could not be read or the handle's pending write could not be flushed. Every refusal or failure leaves the position where it was

### Seeking Examples

**Read from Middle of File:**
```spin2
VAR
  byte header[64]

PUB readFileHeader() | handle
  handle := sd.openFileRead(string("DATA.BIN"))
  if handle < 0
    return

  sd.seekHandle(handle, 256)                  ' Skip first 256 bytes
  sd.readHandle(handle, @header, 64)          ' Read 64-byte header
  sd.closeFileHandle(handle)
```

**Random Access Read:**
```spin2
PUB readRecordAt(record_num, p_record) : status | handle
  ' Assuming 64-byte records; p_record points at a 64-byte buffer the caller owns
  ' Returns the 64 bytes read, or a negative error code
  handle := sd.openFileRead(string("DATABASE.DAT"))
  if handle < 0
    return handle
  status := sd.seekHandle(handle, record_num * 64)
  if status == sd.SUCCESS
    status := sd.readHandle(handle, p_record, 64)
  sd.closeFileHandle(handle)
```

The caller supplies the buffer, so the data is still there after the method returns (a local array is gone once its method returns). A short count from `readHandle()` means a read failure or a record cut short by the end of the file; `handleError()` tells them apart.

---

## File Information

### Getting File Size

```spin2
size := sd.fileSizeHandle(handle)
```

Returns the size of the file in bytes, as an unsigned value: files run up to
`MAX_FILE_SIZE` (4 GB − 256), and a size of 2 GB or more is negative as a signed long.

### Getting Current Position

```spin2
pos := sd.tellHandle(handle)
```

Returns the current read/write position, unsigned like the size.

**Test either result with `isHandleError()`, not with `< 0`.** An error is always a value
from −1 to −255, a band no size or position can take:

```spin2
size := sd.fileSizeHandle(handle)
if sd.isHandleError(size)
  debug("size query failed: ", sdec(size))
```

### Checking for End of File

```spin2
if sd.eofHandle(handle)
  debug("Reached end of file")
```

### Volume Information

```spin2
' Get volume label
debug("Volume: ", zstr(sd.volumeLabel()))

' Get free space (returns sectors, not bytes)
free_sectors := sd.freeSpace()
debug("Free space: ", udec(free_sectors >> 11), " MB")  ' sectors / 2048 = MB
```

`freeSpace()` counts only the volume's own clusters. The spare cells that pad out the end of the FAT read as free on disk but are not clusters, and are not counted.

`freeSpace()` returns at once: it answers from the free count the driver maintains, which the mount takes from the FSInfo sector and every allocation and release moves. That number is a hint. It follows this driver's own files exactly, but it cannot know that another system changed the volume, and a FAT write that fails makes it unknown, so the next call counts the FAT. When the answer must be measured, call `freeSpaceExact()`, which counts every free cluster of the FAT and takes about ten seconds on a 64 GB card. If the driver has no trustworthy count (the volume was not closed cleanly, or its FSInfo sector is missing or invalid), `freeSpace()` counts the FAT itself, as `freeSpaceExact()` does.

### Date and Time

The driver keeps a clock for file timestamps. Call `setDate()` once per driver session, after `start()` or the first `mount()` (and again after every `stop()` and `start()`): from then on the clock keeps time by itself: it is an anchor (your date, the P2's 64-bit system counter at that instant, and the clock rate), and the time at any later instant is computed from it, so no command, however long, loses time. Files created or modified after `setDate()` receive accurate timestamps without further calls.

What to know about the clock:

- **It belongs to the driver session.** `unmount()` and `mount()` keep it running. `stop()` ends it, and the next session starts at the mount default, 2009-01-27 07:00:00, until `setDate()` is called again. Between a `stop()` and the next `start()`, `getDate()` reads that default.
- **`setDate()` is a queued command.** It is served in turn with every other cog's commands, and the time it sets is the time of the call, however long it waited. Before `start()` it returns `E_NOT_MOUNTED` and sets nothing; from a cog whose own async operation is outstanding it returns `E_ASYNC_BUSY`.
- **Two seconds is FAT's storage resolution**, so `getDate()` and the stamps read back even seconds. Each stamp a command writes carries the instant it was written.
- **`getDate()` is a queued request, like `setDate()`.** The worker answers it with the time of the moment it serves it, so a `getDate()` made during a long command (a free-space scan of a large card, a long multi-block transfer) returns when that command ends, with the time then. From a cog whose own async operation is outstanding it is refused: all six values are 0 and `ERROR()` reads `E_ASYNC_BUSY`.
- **The range is 1980–2107.** At 2107-12-31 23:59:58 the clock stops rather than wrapping to 1980.
- **It is not battery-backed.** A reset loses it, so a program sets it at the start of every session.
- **Change `clkfreq` only while the driver is idle, then call `unmount()` and `mount()` at once.** The driver cannot see the change itself: the clock counts at the old rate until the worker notices it, which is at the next driver call, or with no call at the idle worker's next timed wake (about `IDLE_WAKE_MS`, one second, later). A lower clock leaves the clock slow by up to `IDLE_WAKE_MS` x (old rate / new rate - 1) (2.2 s for 320 to 100 MHz, 15 s for 320 to 20 MHz) and a higher clock fast by under a second. The rest of a command that is running across the change is counted at the old rate.
- **With no calls the worker sleeps.** It wakes for each call and otherwise about once a second for a few microseconds of housekeeping, so the idle driver draws almost nothing. While a cog waits inside a driver call, the driver consumes that cog's attention flag (`COGATN` to it); a `COGATN` sent to the worker cog only wakes it early.

**Setting the Clock:**

```spin2
PUB setDate(year, month, day, hour, minute, second) : result
```

| Parameter | Range | Description |
|-----------|-------|-------------|
| `year` | 1980-2107 | Year (FAT32 epoch starts at 1980) |
| `month` | 1-12 | Month |
| `day` | 1-31 | Day |
| `hour` | 0-23 | Hour (24-hour format) |
| `minute` | 0-59 | Minute |
| `second` | 0-59 | Second |

**Returns:** `SUCCESS` (0); `E_INVALID_PARAM` if any value is out of range; `E_NOT_MOUNTED` before `start()`; `E_ASYNC_BUSY` from a cog whose own async operation is outstanding. A refusal sets nothing.

```spin2
' Set the clock once the driver is running -- it keeps time from here until stop()
sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
sd.setDate(2026, 3, 18, 14, 30, 0)

' All files created after this get accurate timestamps
handle := sd.createFileNew(string("TIMESTMP.TXT"))
sd.closeFileHandle(handle)
```

**Reading the Clock:**

```spin2
PUB getDate() : year, month, day, hour, minute, second
```

Returns the clock: the date and time the next new or changed file is stamped with. It is a queued request: the worker computes the time from its own reading of the system counter when it serves the call, exactly as it computes a directory entry's stamp, so the six results always belong to one instant, whichever cog calls. The call waits its turn behind other cogs' calls and behind the command the worker is running, and returns the time of the moment it was served.

- Outside a driver session (before the first `start()`, and after `stop()`) no worker answers: it returns the mount default, 2009-01-27 07:00:00, and `ERROR()` reads `E_NOT_MOUNTED`. Inside a session, before `mount()` or `setDate()`, the worker answers with the same default and `ERROR()` reads `SUCCESS`.
- From a cog whose own async operation is outstanding it is refused, as every blocking call is: all six values are 0 and `ERROR()` reads `E_ASYNC_BUSY`. Collect the operation with `getResult()`, or cancel it, first.

Seconds are even values only (FAT32 stores seconds / 2).

```spin2
' Read current driver clock
year, month, day, hour, minute, second := sd.getDate()
debug("Date: ", udec(year), "-", udec(month), "-", udec(day))
debug("Time: ", udec(hour), ":", udec(minute), ":", udec(second))
```

---

## File Management

### Deleting Files

```spin2
PUB deleteFile(name_ptr) : status
```

Deletes the named file, or an empty directory, from the current directory. Returns `SUCCESS` (0) on success, a negative error code on failure. The file must not be open. A directory must not be open with `openDirectory()` and must not be the current directory of a running cog (your own included): either returns `E_FILE_OPEN`, so close the handle or `changeDirectory()` elsewhere first. A directory that still has entries returns `E_DIR_NOT_EMPTY`; delete its contents first. `sd.error()` returns the same code.

```spin2
if sd.deleteFile(@"OLD_DATA.TXT") == sd.SUCCESS
    debug("File deleted")
else
    debug("Delete failed, error: ", sdec(sd.error()))
```

### Renaming Files and Directories

```spin2
PUB rename(old_name, new_name) : status
```

Renames a file or directory, and never moves it out of its directory. `old_name` may be a path (a plain name is looked up in the current directory), and the entry is renamed where it is found. Of `new_name` only the last component counts, so `rename("SUB/OLD.TXT", "NEW.TXT")` and `rename("SUB/OLD.TXT", "ELSE/NEW.TXT")` both leave `NEW.TXT` in `SUB`; use `moveFile()` to change directory. The new name must be an 8.3 name (see the naming rules above). A file or directory with an open handle, and a read-only entry, are refused (`E_FILE_OPEN`, `E_FILE_PROTECTED`). Returns `SUCCESS` (0) on success, a negative error code on failure: for example `E_FILE_NOT_FOUND` if the source doesn't exist, or `E_FILE_EXISTS` if the destination name is already in use.

```spin2
if sd.rename(@"DRAFT.TXT", @"FINAL.TXT") <> sd.SUCCESS
  debug("Rename failed: ", sdec(sd.error()))
```

### Moving Files Between Directories

```spin2
PUB moveFile(name_ptr, dest_folder) : result
```

Moves a file from the current directory into a different directory. The destination must be an existing directory name or path.

```spin2
' Move LOG.TXT from current directory into the ARCHIVE directory
sd.moveFile(@"LOG.TXT", @"ARCHIVE")
```

Returns `SUCCESS` (0) or a negative error code: `E_FILE_NOT_FOUND` when the file or the destination folder is not there, `E_NOT_A_DIR` when the destination names something that is not a directory, `E_FILE_OPEN` when a handle has the file open, and `E_FILE_EXISTS` when the file is already in the destination folder (moving a file onto its own directory, `"/"` included, is refused this way and the file stays where it is) or the destination already holds that name. A directory that cannot be read while looking up the file or the destination reports that read's own code, for example `E_CRC_ERROR`.

---

## Multi-Cog Access

### Concept

The P2 has 8 cogs, and the SD driver is designed for safe concurrent access from any of them. The driver runs a dedicated worker cog that owns the SPI bus — your application cogs never touch it directly. Each cog that calls the driver has its own mailbox slot: a call writes its request there and joins an arrival queue, and the worker serves the queue first come, first served, publishing each answer into the asking cog's own slot. A call waits only for the calls other cogs made before it.

### What Each Cog Gets

- **Its own current working directory (CWD)** — cog A can navigate to `/LOGS` while cog B works in `/DATA`. Every cog starts at the root when the volume is mounted
- **State that ends with the cog** — when a cog stops, the driver releases what it kept for it: its CWD goes back to the root, its error slot and entry copy are cleared, and an async operation it left uncollected ends. This happens at the next command any cog sends, or within about a second while the worker is idle. The driver sees only whether a cog id is running, so a task started on that id before either comes (the worker busy without a break since the stop, or the driver idle for under a second) can still find the stopped task's state; a task that uses relative paths and may start that way on a reused cog id calls `changeDirectory(@"/")` first
- **⚠ A request of a cog that has stopped can still run, with the stopped program's buffer pointers**, when a new program starts on the same cog id before the worker reaches that request (a NEWCOG launch takes a free cog whose even/odd pair partner is running, the lowest such, and otherwise the lowest free cog, and the choice depends only on which cogs are running, so a program stopped and another started with the same other cogs running gets the same id). Never stop a cog that is inside a driver call, or that has an async operation outstanding, and then start another program before the driver has seen the stop: cancel or collect first
- **Its own async operation** — each cog may have one async operation outstanding, and several cogs may have one at once. While a cog's is outstanding, that cog's other calls return `E_ASYNC_BUSY` at once (except `isComplete()`, `getResult()`, `cancelAsync()` and `stop()`); other cogs are never blocked by it
- **Its own error slot** — `error()` returns the last error for the calling cog only
- **Its own results** — the handle, count, size or position a call returns, and the directory entry a listing returns (the pointer, `fileName()`, `fileSize()`, `attributes()`), belong to the calling cog: another cog's call made at the same moment never replaces them
- **Shared file handles** — handles are allocated from a common pool and can be used from any cog. A handle one cog has closed is refused (`E_INVALID_HANDLE`) in every cog, so a stale copy held elsewhere cannot act on the file that next takes its slot

### Singleton Pattern

All OBJ instances of the driver share the same worker cog. This means you don't need to pass a driver reference between cogs — just declare the OBJ in each cog's top-level object:

```spin2
OBJ
    sd : "micro_sd_fat32_fs"

PUB readerTask() | handle, buf[128], bytes_read
    ' This cog can use sd.* immediately — it shares the already-mounted driver
    handle := sd.openFileRead(@"SENSOR.DAT")
    if handle >= 0
        repeat
            bytes_read := sd.readHandle(handle, @buf, 512)
            if bytes_read <= 0                  ' 0 = end of file, negative = read failed
                quit
            processData(@buf, bytes_read)
        sd.closeFileHandle(handle)
```

### Rules for Multi-Cog Access

1. **Any cog may start the driver, and several may at once.** `start()`, the first `mount()` and `initCardOnly()` all go through one guarded launch section that one cog enters at a time: the first starts the worker, and every other finds it running. A `start()` never reports a stopping worker as started: made while a `stop()` is under way (posted, running its final unmount and the hand-back that leaves the card idle, or closing), it waits up to 100 ms for the session to end and then starts a new worker, or returns `E_DRIVER_BUSY` and starts nothing. A `stop()` with an unmount and a hand-back to run usually outlasts that bound, so expect `E_DRIVER_BUSY` and call `start()` again once `stop()` has returned. It is still simplest to `mount()` before starting other cogs that use the driver. Once the worker runs, a `mount()` from another cog is safe: the worker checks on the worker whether the volume is already mounted, and a second mount returns `SUCCESS` and changes nothing.
2. **One writer per file.** Only one write handle per file is allowed across all cogs. Different files can be open for writing simultaneously.
3. **Close handles when done.** Handles are a shared resource (default 6 total).
4. **`stop()` and `unmount()` end the session for every cog.** `stop()` is queued like any call: the calls other cogs made before it are served first, and it never stops the worker inside a command. Every cog queued behind it is answered `E_NOT_MOUNTED`. It never waits for another cog's async result to be collected: that result was answered before `stop()`'s turn and stays collectable, so the other cog's `getResult()` still returns it. `stop()` cancels its own cog's async operation first. A second `stop()` made meanwhile returns `SUCCESS`. After `stop()`, every call from any cog that needs the worker returns `E_NOT_MOUNTED` until `mount()`, `initCardOnly()` or `start()` starts the driver again (and `stop()` itself returns `SUCCESS`); a `start()` made while a `stop()` is under way waits up to 100 ms for the session to end and then starts a new worker (`E_DRIVER_BUSY` if the wait runs out, which a `stop()` with an unmount and a hand-back to run usually causes; retry once `stop()` has returned). `unmount()` releases every cog's open handles. Finish the other cogs' use of the driver first.
5. **The driver uses two hardware locks.** It allocates them at `start()` and returns them at `stop()`. After a worker stopped some other way (a `COGSTOP`, or a `COGINIT` over its cog), every cog waiting on it gets `E_NOT_MOUNTED` within about a millisecond, and the next `stop()` or `start()` returns the locks. If another program starts on the driver's worker cog after that worker was stopped some other way than `stop()`, the next `start()` or `stop()` can take up to 0.7 s longer. `start()` returns `E_DRIVER_BUSY` when a stop or that recovery is still under way when its wait runs out (`mount()` and `initCardOnly()` return it through `start()`); `stop()` never does. Retry.
6. **Attention.** While a cog waits inside a driver call, the driver consumes that cog's attention flag (`COGATN` to it).
7. **Tasks.** The cooperative tasks of one cog share that cog's slot: a blocking call holds every task on the cog, an async start makes the slot busy for all of them, and one task's `getResult()` collects another task's result. Use the driver from one task per cog.
8. **A command that never finishes holds everyone.** In a build with `SD_INCLUDE_STACK_CHECK` (never a shipping tier), a worker-stack overflow halts the worker while it still holds its alive lock; the caller being served, every cog queued behind it, and a later `stop()` then wait for ever.

> **See also:** `src/EXAMPLES/SD_example_multicog.spin2` for a complete working example.

---

## Non-Blocking (Async) File I/O

### Concept

The standard `readHandle()` and `writeHandle()` calls are **blocking** — the calling cog waits until the SD card finishes. For many applications this is fine. But when your cog has real-time work — sensor polling, control loops, display updates — those 5-50ms SD transfers waste millions of clock cycles.

The async API lets you **start** a read or write, **keep running** while the worker cog handles the SD transfer, then **collect the result** when you're ready.

### Enabling the Async API

The async methods require the `SD_INCLUDE_ASYNC` feature flag:

```spin2
#pragma exportdef SD_INCLUDE_ASYNC

OBJ
  sd : "micro_sd_fat32_fs"
```

(`SD_INCLUDE_ALL` also enables it.)

### The Three-Phase Pattern

```
1. START   — sd.startReadHandle() or sd.startWriteHandle()
             Returns immediately with PENDING (1)
2. DO WORK — Your cog runs freely while the SD transfer happens
             Poll sd.isComplete() when convenient
3. COLLECT — sd.getResult() returns bytes read/written
             Frees this cog's slot for its next call
```

### API Reference

| Method | Description |
|--------|-------------|
| `startReadHandle(handle, buffer, count)` | Begin async read. Returns `PENDING` (1) or negative error |
| `startWriteHandle(handle, buffer, count)` | Begin async write. Returns `PENDING` (1) or negative error |
| `isComplete()` | Returns `TRUE` if the operation has finished (or the worker stopped before answering it) |
| `getResult()` | Returns bytes read/written (or error), waiting if needed. Frees this cog's slot |
| `cancelAsync()` | Waits for worker to finish, discards the count (a negative status is still returned), frees this cog's slot |

### Important: One Async Operation Per Cog

Each cog has its own mailbox slot, so **each cog may have one async operation outstanding,
and several cogs may have one at the same time**. One cog's operation never blocks or refuses
another cog's call. While your cog's operation is outstanding (queued, running, or answered and
not yet collected):

- Your own cog's other calls (`readHandle()`, `closeFileHandle()`, `unmount()`, a second
  `startReadHandle()`, ...) return `E_ASYNC_BUSY` at once — collect or cancel first. Such a
  refusal never changes the pending result. `isComplete()`, `getResult()`, `cancelAsync()`
  and `stop()` are the exceptions; `stop()` cancels the operation first.
- Call `getResult()` as soon as you're ready for the data.
- If you need to bail out, call `cancelAsync()` (it still waits for the SPI transfer to finish safely).

### Important: An Async Operation Belongs to One Cog

The operation **belongs to the cog that started it**. Only that cog may collect it
with `getResult()` or drop it with `cancelAsync()`; another cog calling either gets
`E_NO_ASYNC_OP` (it has no operation of its own) and changes nothing. `isComplete()` likewise
reports `FALSE` in a cog that has no operation outstanding.

An operation answered before another cog's `stop()` keeps its result: `getResult()` returns it
after the stop. One queued behind a `stop()`, or whose worker was stopped some other way, is
answered `E_NOT_MOUNTED`.

### Error Codes

| Code | Constant | Description |
|------|----------|-------------|
| 1 | `PENDING` | Operation launched successfully |
| -95 | `E_ASYNC_BUSY` | This cog already has an async operation outstanding |
| -96 | `E_NO_ASYNC_OP` | This cog has no async operation to get a result from |

### Example: Async Read with Sensor Polling

```spin2
#pragma exportdef SD_INCLUDE_ASYNC

OBJ
  sd : "micro_sd_fat32_fs"

VAR
  byte file_buf[512]

PUB dataAcquisition() | handle, status, bytes_read
  handle := sd.openFileRead(string("CONFIG.DAT"))
  if handle < 0
    return

  ' Phase 1: Start the read
  status := sd.startReadHandle(handle, @file_buf, 512)
  if status <> sd.PENDING
    debug("Async start failed: ", sdec(status))
    sd.closeFileHandle(handle)
    return

  ' Phase 2: Do useful work while SD card transfers data
  repeat until sd.isComplete()
    pollSensors()                                ' Real-time work continues!
    updateControlLoop()

  ' Phase 3: Collect the result
  bytes_read := sd.getResult()
  if bytes_read > 0
    processConfig(@file_buf, bytes_read)

  sd.closeFileHandle(handle)
```

### Example: Async Write for Data Logging

```spin2
PUB logWithAsync(handle, p_data, count) | status, result
  ' Start the write — returns immediately
  status := sd.startWriteHandle(handle, p_data, count)
  if status <> sd.PENDING
    return status

  ' Cog continues running while the write happens
  repeat until sd.isComplete()
    readNextSensorSample()

  ' Collect result
  result := sd.getResult()
  if result < 0
    debug("Write error: ", sdec(result))
  return result
```

### When to Use Async vs Blocking

| Situation | Use |
|-----------|-----|
| Simple file operations, no time pressure | `readHandle()` / `writeHandle()` (blocking) |
| Cog has real-time work during SD transfers | `startReadHandle()` / `startWriteHandle()` (async) |
| Multiple cogs issuing frequent SD commands | Either: each cog's calls are served in arrival order, and an async operation blocks no other cog |
| Single cog with control loop + logging | Async (keeps control loop responsive) |

---

## File Defragmentation

### Concept

FAT32 fragmentation occurs when a file's clusters are scattered across the disk instead of stored contiguously. This hurts read/write throughput (multi-block CMD18/CMD25 transfers only work on contiguous sectors) and is critical for the P2 boot file which must be contiguous.

The defrag API lets you query fragmentation, compact individual files, and pre-allocate contiguous space for new files. Enable it with `SD_INCLUDE_DEFRAG`.

### Enabling the Defrag API

```spin2
#pragma exportdef SD_INCLUDE_DEFRAG

OBJ
    sd : "micro_sd_fat32_fs"
```

### Checking if a File is Contiguous

```spin2
PUB check_boot_file() | frags
    ' Quick boolean check
    if not sd.isFileContiguous(@"_BOOT_P2.BIX")
        debug("Boot file is fragmented!")

    ' Detailed fragment count
    frags := sd.fileFragments(@"_BOOT_P2.BIX")
    if frags > 1
        debug("Boot file has ", udec_(frags), " fragments")
```

`fileFragments()` returns the number of non-contiguous runs in the cluster chain (1 = fully contiguous). `isFileContiguous()` is a convenience wrapper that returns TRUE when the fragment count is 1.

Both of these return a **plain boolean**, never an error code mixed in. A query that fails reports `FALSE` — "not contiguous, or not known to be" — and `error()` says which. That is the safe reading: an error that reported TRUE would let you skip a compaction the file actually needed.

### Compacting a Fragmented File

```spin2
PUB ensure_boot_contiguous() | result
    if not sd.isFileContiguous(@"_BOOT_P2.BIX")
        result := sd.compactFile(@"_BOOT_P2.BIX")
        if result == 0
            debug("Boot file compacted successfully")
        else
            debug("Compaction failed: ", sdec_(result))
```

`compactFile()` relocates the file's clusters into a contiguous chain. It performs a full read-back verification after every cluster copy to ensure data integrity — a corrupted boot file would brick the device.

**Requirements:**
- The file must be **closed** (no active read or write handles). Returns `E_FILE_OPEN_FOR_COMPACT` (-62) otherwise.
- Sufficient contiguous free space must exist on the card. Returns `E_NO_CONTIGUOUS_SPACE` (-61) if not.
- This is a maintenance operation, not a hot path — it may take several seconds for large files.

**Safety:** The copy-then-free strategy means the file is always readable during compaction. Worst case on power loss is orphaned clusters (wasted space, not data loss), recoverable by FSCK.

### Creating a Pre-Allocated Contiguous File

When you know the file size in advance (firmware images, fixed-size logs, configuration blocks), you can pre-allocate contiguous space at creation time:

```spin2
PUB write_firmware_image(p_data, data_size) | handle, written
    handle := sd.createFileContiguous(@"FIRMWARE.BIN", data_size)
    if handle < 0
        debug("Failed to create contiguous file: ", sdec_(handle))
        return handle

    written := sd.writeHandle(handle, p_data, data_size)
    sd.closeFileHandle(handle)

    ' Verify contiguity (should always be true)
    if sd.isFileContiguous(@"FIRMWARE.BIN")
        debug("Firmware written contiguously: ", udec_(written), " bytes")
```

`createFileContiguous()` finds a contiguous run of free clusters large enough for the specified size, allocates the entire chain upfront, and returns a write handle. Subsequent `writeHandle()` calls fill the pre-allocated space without ever calling the allocator — guaranteed no fragmentation.

If the pre-allocated space is exhausted (caller writes more than `file_size` bytes), `writeHandle()` accepts the bytes that fit in the reservation and stops. A write that cannot place any byte returns `E_NO_CONTIGUOUS_SPACE`, and a short count has `E_NO_CONTIGUOUS_SPACE` in `handleError()`. The driver does not grow a contiguous file past its reservation.

### API Reference

| Method | Description |
|--------|-------------|
| `fileFragments(path)` | Count non-contiguous runs (1 = contiguous, 0 = empty file) |
| `isFileContiguous(path)` | TRUE only if the count was obtained AND equals 1 (see `error()`) |
| `compactFile(path)` | Relocate to contiguous clusters with read-back verify |
| `createFileContiguous(path, size)` | Create file with pre-allocated contiguous chain |

### Error Codes

| Code | Constant | Meaning |
|------|----------|---------|
| -61 | `E_NO_CONTIGUOUS_SPACE` | No contiguous free cluster run large enough |
| -62 | `E_FILE_OPEN_FOR_COMPACT` | File has active handles (close first) |
| -63 | `E_VERIFY_FAILED` | Read-back verification failed after copy |

### Fragmentation Prevention

The driver also uses **next-fit allocation** (always enabled, no flag needed) which starts each cluster search from where the previous allocation left off instead of always starting at cluster 2. This keeps sequential writes contiguous automatically and reduces fragmentation on normal file operations.

---

## Error Handling

### Checking for Errors

```spin2
PUB error() : status
```

Returns the error code from the most recent operation. Thread-safe (each cog has its own error slot).

### Error Codes

| Code | Constant | Description |
|------|----------|-------------|
| 0 | `SUCCESS` | No error |
| -1 | `E_TIMEOUT` | Card didn't respond in time |
| -2 | `E_NO_RESPONSE` | RESERVED -- never produced; a card that does not answer reports `E_TIMEOUT` or `E_BAD_RESPONSE` |
| -3 | `E_BAD_RESPONSE` | Unexpected response from card |
| -4 | `E_CRC_ERROR` | A CRC check failed: a data block's CRC-16, or a command the card refused on its CRC-7 |
| -5 | `E_WRITE_REJECTED` | Card rejected write operation |
| -6 | `E_CARD_BUSY` | **Reserved** — never returned; a busy that outlasts its ceiling is `E_CARD_NEEDS_POWER_CYCLE` |
| -8 | `E_NO_CARD` | No card, or a card that does not respond: if a card is inserted, power-cycle it. The card did not answer CMD0 and the driver's card state is not `CST_NEEDS_POWER_CYCLE` (an empty socket reads this way, and so does a card left busy before this session or in a way it did not witness; the Edge socket has no card-detect line to tell them apart) |
| -11 | `E_CARD_NEEDS_POWER_CYCLE` | The driver could not return the card to a known state (a busy outlasted its ceiling, or a recovery failed). It comes from the driver's card state (`cardState()`): `mount()` and `initCardOnly()` return it instead of `E_NO_CARD`, and a read or write whose card gives no answer returns it instead of `E_TIMEOUT`. `stop()` returns it when the card was not left idle. Call `unmount()` (it sends the card nothing in this state), remove power from the card (reseating alone does not help), then `mount()` again, and check the volume. `E_CARD_WEDGED` is its former name, the same value |
| -20 | `E_NOT_MOUNTED` | Filesystem not mounted |
| -49 | `E_DIR_FULL` | Directory full and at its size limit (65,536 entries), so it cannot grow. The path IS valid. A full directory below the limit grows when a create needs room. |
| -21 | `E_INIT_FAILED` | **Reserved — never returned.** Superseded by specific init causes (`E_NO_CARD`, `E_CARD_NEEDS_POWER_CYCLE`, `E_BAD_RESPONSE`, `E_TIMEOUT`, `E_IO_ERROR`). |
| -22 | `E_NOT_FAT32` | Card not formatted as FAT32, or its boot sector describes a volume the driver will not mount (for example a root directory cluster the volume does not have) |
| -23 | `E_BAD_SECTOR_SIZE` | Sector size not 512 bytes |
| -24 | `E_BAD_FSINFO` | FSInfo sector signatures invalid (free-space hint cannot be updated) |
| -25 | `E_BAD_CHAIN` | Cluster chain disagrees with the directory entry, a directory's chain is cyclic, or a chain or directory entry names a cluster the volume cannot have |
| -26 | `E_STACK_OVERFLOW` | Worker cog wrote past its stack -- nothing it reports can be trusted |
| -27 | `E_METADATA_PROTECTED` | Raw write below the mounted volume's boot sector refused -- not a fault; use `initCardOnly()` or `unmount()` first |
| -40 | `E_FILE_NOT_FOUND` | File doesn't exist |
| -41 | `E_FILE_EXISTS` | File already exists |
| -42 | `E_NOT_A_FILE` | Expected file, found directory |
| -43 | `E_NOT_A_DIR` | Expected directory, found file |
| -45 | `E_FILE_NOT_OPEN` | RESERVED -- never produced; a closed handle reports `E_INVALID_HANDLE` |
| -46 | `E_END_OF_FILE` | Read past end of file |
| -47 | `E_FILE_OPEN` | `deleteFile()`, `rename()` or `moveFile()` on a file that has an open handle -- close it first. `deleteFile()` and `rename()` also on a directory that has a directory handle open, and `deleteFile()` on a directory that is a running cog's current directory -- close the handle, or change directory away, first |
| -50 | `E_FILE_TOO_LARGE` | The file would pass `MAX_FILE_SIZE` (4 GB − 256): a write stopped at the cap, an entry above the cap was refused at open, or `createFileContiguous()` was asked for more |
| -60 | `E_DISK_FULL` | No free clusters: a write or a new directory needs one, or a full directory needs one to grow into. Freeing space cures it. |
| -64 | `E_NO_LOCK` | Couldn't allocate a hardware lock (the driver needs two) |
| -65 | `E_NO_COG` | No free cog to run the worker (all eight in use), or the worker launched did not start |
| -66 | `E_DRIVER_BUSY` | `start()` found a stop or a recovery still under way when its wait ran out; `mount()` and `initCardOnly()` return it through `start()`. `stop()` never returns it. Retry, it clears by itself |
| -7 | `E_IO_ERROR` | I/O error during read or write |
| -90 | `E_TOO_MANY_FILES` | All file handles in use |
| -91 | `E_INVALID_HANDLE` | Not a live handle: out of range, never issued, closed, or stale |
| -92 | `E_FILE_ALREADY_OPEN` | File already open (same path) |
| -93 | `E_WRONG_HANDLE_KIND` | A live handle of the wrong kind for this operation: a directory handle for a file method, a file handle for a directory method, or a write on a read handle (former name `E_NOT_A_DIR_HANDLE`, kept as an alias) |
| -94 | `E_INVALID_PARAM` | A parameter out of range, such as a negative `readHandle()` or `writeHandle()` count |
| -95 | `E_ASYNC_BUSY` | This cog already has a request outstanding: its own async operation is in flight or not yet collected (defined in every build) |

### Error Handling Pattern

```spin2
PUB safeFileOperation() | handle
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    case sd.error()
      sd.E_TIMEOUT:
        debug("Card not inserted or not responding")
      sd.E_NOT_FAT32:
        debug("Card not formatted as FAT32")
      sd.E_CARD_NEEDS_POWER_CYCLE:
        debug("Remove power from the card, then mount again")
      other:
        debug("Mount failed, error: ", sdec(sd.error()))
    return

  handle := sd.openFileRead(string("DATA.TXT"))
  if handle < 0
    if sd.error() == sd.E_FILE_NOT_FOUND
      ' Create the file
      handle := sd.createFileNew(string("DATA.TXT"))

  if handle >= 0
    ' ... perform operations ...
    sd.closeFileHandle(handle)

  sd.unmount()
```

---

## Complete Examples

### Example 1: Configuration File Reader

```spin2
CON
  SD_BASE = 56, SD_SCK = SD_BASE + 5, SD_CS = SD_BASE + 4, SD_MOSI = SD_BASE + 3, SD_MISO = SD_BASE + 2
  MAX_LINE = 80

OBJ
  sd : "micro_sd_fat32_fs"

VAR
  byte line_buffer[MAX_LINE]

PUB readConfig() | handle, charIdx, ch
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    return false

  handle := sd.openFileRead(string("CONFIG.INI"))
  if handle < 0
    sd.unmount()
    return false

  ' Read file line by line
  repeat
    charIdx := 0
    repeat
      if sd.readHandle(handle, @ch, 1) <= 0   ' 0 = end of file, negative = read failed
        quit
      if ch == 10                             ' Newline
        quit
      if ch <> 13 and charIdx < MAX_LINE - 1  ' Skip CR, check buffer
        line_buffer[charIdx++] := ch

    line_buffer[charIdx] := 0                 ' Null terminate

    if charIdx > 0
      processConfigLine(@line_buffer)

    if sd.eofHandle(handle)
      quit

  sd.closeFileHandle(handle)
  sd.unmount()
  return true
```

### Example 2: Data Logger

```spin2
CON
  SD_BASE = 56, SD_SCK = SD_BASE + 5, SD_CS = SD_BASE + 4, SD_MOSI = SD_BASE + 3, SD_MISO = SD_BASE + 2

OBJ
  sd : "micro_sd_fat32_fs"

VAR
  byte log_name[13]
  long log_handle

PUB startLogging() | handle
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    return false

  ' Set timestamp
  sd.setDate(2026, 2, 3, 12, 0, 0)

  ' Create logs directory if needed
  if sd.changeDirectory(string("LOGS")) <> sd.SUCCESS
    sd.newDirectory(string("LOGS"))
    sd.changeDirectory(string("LOGS"))

  ' Find next available log number
  findNextLogName()

  ' Create the new log file
  log_handle := sd.createFileNew(@log_name)
  if log_handle < 0
    sd.unmount()
    return false

  sd.writeHandle(log_handle, string("=== Log Started ===", 13, 10), 21)
  return true

PUB logEntry(message) | len
  len := strsize(message)
  sd.writeHandle(log_handle, message, len)
  sd.writeHandle(log_handle, string(13, 10), 2)
  sd.syncHandle(log_handle)                   ' Ensure data is saved

PUB stopLogging()
  sd.writeHandle(log_handle, string("=== Log Ended ===", 13, 10), 19)
  sd.closeFileHandle(log_handle)
  sd.changeDirectory(string("/"))
  sd.unmount()

PRI findNextLogName() | num, handle
  num := 0
  repeat
    formatLogName(num)
    handle := sd.openFileRead(@log_name)
    if handle < 0
      quit                                    ' Found unused name
    sd.closeFileHandle(handle)
    num++

PRI formatLogName(num) | d10, d1
  ' Format as "LOG00.TXT" through "LOG99.TXT"
  d10 := num / 10
  d1 := num // 10
  bytemove(@log_name, string("LOG00.TXT"), 10)
  log_name[3] := "0" + d10
  log_name[4] := "0" + d1
```

### Example 3: Binary Record File

```spin2
CON
  SD_BASE = 56, SD_SCK = SD_BASE + 5, SD_CS = SD_BASE + 4, SD_MOSI = SD_BASE + 3, SD_MISO = SD_BASE + 2
  RECORD_SIZE = 32

OBJ
  sd : "micro_sd_fat32_fs"

PUB readRecord(filename, record_num, p_dest) : success | handle, size
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    return false

  handle := sd.openFileRead(filename)
  if handle < 0
    sd.unmount()
    return false

  ' Check if record exists. The size is unsigned, so test for an error first, then compare
  ' with +> (a file of 2 GB or more is negative as a signed long)
  size := sd.fileSizeHandle(handle)
  if sd.isHandleError(size) or (record_num + 1) * RECORD_SIZE +> size
    sd.closeFileHandle(handle)
    sd.unmount()
    return false

  ' Seek to record position and read
  sd.seekHandle(handle, record_num * RECORD_SIZE)
  sd.readHandle(handle, p_dest, RECORD_SIZE)

  sd.closeFileHandle(handle)
  sd.unmount()
  return true

PUB appendRecord(filename, p_src) : success | handle
  if sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK) < 0
    return false

  ' Try to open existing (appends), or create new
  handle := sd.openFileWrite(filename)
  if handle < 0
    handle := sd.createFileNew(filename)
    if handle < 0
      sd.unmount()
      return false

  sd.writeHandle(handle, p_src, RECORD_SIZE)

  sd.closeFileHandle(handle)
  sd.unmount()
  return true
```

---

## Example Programs

The `src/EXAMPLES/` directory contains compilable, self-contained programs you can run directly on P2 hardware. Each demonstrates a common usage pattern:

| Program | What It Teaches |
|---------|-----------------|
| `SD_example_read_write.spin2` | Complete file lifecycle: create, write, close, re-open, read back |
| `SD_example_data_logger.spin2` | Append-mode logging with `syncHandle()` for power-fail safety |
| `SD_example_directory_walk.spin2` | Directory listing (both APIs), file delete, rename, subdirectory creation |
| `SD_example_multicog.spin2` | Two cogs accessing different files concurrently |

See `src/EXAMPLES/README.md` for build instructions and detailed descriptions.

---

## Architecture Notes

### Singleton Pattern

The driver uses a singleton pattern: all object instances share the same worker cog and state. This has important implications:

```spin2
OBJ
  sd1 : "micro_sd_fat32_fs"    ' First instance
  sd2 : "micro_sd_fat32_fs"    ' Second instance - shares same driver!

PUB example()
  sd1.mount(CS, MOSI, MISO, SCK)
  ' sd2 can now use the mounted card too - same driver instance
  handle := sd2.openFileRead(string("TEST.TXT"))

  ' WARNING: stop() from ANY instance affects ALL instances
  sd1.stop()   ' This will also stop sd2's access!
```

### Worker Cog

All SPI operations are performed by a dedicated worker cog. This:
- Isolates timing-sensitive SPI operations from your application code
- Provides multi-cog safety through one mailbox slot per cog and a first-come, first-served arrival queue
- Allows the main cog to continue other work during SD operations

### Memory Usage

| Resource | Usage |
|----------|-------|
| Cogs | 1 (worker) |
| Locks | 2, allocated at `start()` and returned at `stop()` |
| Hub RAM | ~6KB (handles + worker stack + sector buffers) |

---

## API Quick Reference

These methods are always available in the core driver (no feature flags required).

### Lifecycle
| Method | Description |
|--------|-------------|
| `mount(cs, mosi, miso, sck)` | Mount card, returns true/false |
| `unmount()` | Unmount card cleanly |
| `stop()` | Stop worker cog once any other cog's command in progress has finished; returns the final unmount's status |
| `error()` | Last error code for calling cog |
| `handleError(handle)` | Why the last read/write on this handle came up short |
| `lastFlushError()` | First failure of an automatic background flush (sticky) |
| `clearFlushError()` | Clear the automatic-flush error report |
| `checkStackGuard()` | Verify worker cog stack integrity (always compiled) |

### Handle-Based File Operations
| Method | Description |
|--------|-------------|
| `openFileRead(path)` | Open for reading, returns handle |
| `openFileWrite(path)` | Open for append writing, returns handle |
| `createFileNew(path)` | Create new file for writing, returns handle |
| `closeFileHandle(handle)` | Close file handle, flush writes |
| `readHandle(handle, buffer, count)` | Read bytes; count read, `0` only at EOF, negative if nothing moved (short count: see `handleError()`) |
| `writeHandle(handle, buffer, count)` | Write bytes; count written, negative if nothing accepted (short count: see `handleError()`) |
| `seekHandle(handle, position)` | Set file position, returns SUCCESS (0) or error |
| `tellHandle(handle)` | Get current position (unsigned; test with `isHandleError()`) |
| `eofHandle(handle)` | Check if at end of file (TRUE if the query failed too -- see `error()`) |
| `fileSizeHandle(handle)` | Get file size by handle (unsigned; test with `isHandleError()`) |
| `isHandleError(value)` | TRUE when a value from `tellHandle()` or `fileSizeHandle()` is an error code (-1 to -255) |
| `syncHandle(handle)` | Flush writes on handle |
| `syncAllHandles()` | Flush all open handles |

### File Management
| Method | Description |
|--------|-------------|
| `deleteFile(name)` | Delete file |
| `rename(old, new)` | Rename file or directory |
| `moveFile(name, dest)` | Move file to directory |

### Directories
| Method | Description |
|--------|-------------|
| `changeDirectory(name)` | Change current directory (per-cog CWD) |
| `newDirectory(name)` | Create new directory |
| `readDirectory(index)` | Get CWD entry at index |
| `openDirectory(path)` | Open directory for enumeration, returns handle |
| `readDirectoryHandle(handle)` | Read next entry from directory handle |
| `closeDirectoryHandle(handle)` | Close directory handle, returns status |

### Information
| Method | Description |
|--------|-------------|
| `fileName()` | Name of the calling cog's last listed, opened or created entry |
| `fileSize()` | Size in bytes of that entry |
| `attributes()` | Attributes of that entry |
| `volumeLabel()` | Card volume label |
| `setVolumeLabel(label)` | Set volume label |
| `freeSpace()` | Free sectors on card, from the driver's maintained count (instant; a hint) |
| `freeSpaceExact()` | Free sectors on card, counted from the whole FAT (slow on a large card) |
| `sectorsPerCluster()` | Sectors per cluster (power of 2: 1..128) |
| `setDate(y,m,d,h,mi,s)` | Set the clock for this driver session (a queued command; `E_NOT_MOUNTED` before `start()`); `stop()` ends it |
| `getDate()` | Get current clock (returns year, month, day, hour, minute, second); the mount default 2009-01-27 07:00:00 outside a session |
| `cardState()` | The driver's record of the card's state (`CST_*`) and why (`CSRN_*`) |
| `driverVersion()` | Driver version as three numbers (major, minor, patch) |
| `driverVersionString()` | Driver version as printable text, e.g. `"1.9.1"` |

### Utilities
| Method | Description |
|--------|-------------|
| `syncDirCache()` | Force directory cache re-read |
| `sync()` | Flush all pending writes |

---

## Conditional API Modules

The driver supports optional feature modules enabled via `#pragma exportdef` in your top-level file. This keeps the core driver small (24 KB) for applications that only need standard file operations.

To enable a module, add the pragma **before** the OBJ declaration:

```spin2
#pragma exportdef SD_INCLUDE_RAW
#pragma exportdef SD_INCLUDE_REGISTERS

OBJ
  sd : "micro_sd_fat32_fs"
```

To enable the nine feature modules at once: `ASYNC`, `DEFRAG`, `RAW`, `REGISTERS`,
`SPEED`, `DEBUG`, `HEALTH`, `ADVANCED` and `INSTRUMENT`. It does **not** enable `SD_INCLUDE_TEST_HOOKS`,
`SD_INCLUDE_STACK_CHECK` or `SD_INCLUDE_STACK_REPORT`; export
those by name if you want them:

```spin2
#pragma exportdef SD_INCLUDE_ALL

OBJ
  sd : "micro_sd_fat32_fs"
```

### SD_INCLUDE_ASYNC - Non-Blocking File I/O

For applications where the calling cog must keep running during SD transfers. See [Non-Blocking (Async) File I/O](#non-blocking-async-file-io) for detailed usage.

| Method | Description |
|--------|-------------|
| `startReadHandle(handle, buffer, count)` | Begin async read, returns `PENDING` (1) |
| `startWriteHandle(handle, buffer, count)` | Begin async write, returns `PENDING` (1) |
| `isComplete()` | Check if async operation has finished |
| `getResult()` | Get bytes read/written; frees this cog's slot |
| `cancelAsync()` | Discard the count; frees this cog's slot |

### SD_INCLUDE_DEFRAG - File Defragmentation

For applications that need contiguous file storage (boot files, firmware images) or want to query and repair fragmentation. See [File Defragmentation](#file-defragmentation) for detailed usage.

| Method | Description |
|--------|-------------|
| `fileFragments(path)` | Count non-contiguous cluster chain runs (1 = contiguous) |
| `isFileContiguous(path)` | TRUE only if the count was obtained AND equals 1 (see `error()`) |
| `compactFile(path)` | Relocate file to contiguous clusters with read-back verify |
| `createFileContiguous(path, size)` | Create file with pre-allocated contiguous chain |

### SD_INCLUDE_RAW - Raw Sector Access

For low-level operations like formatting, partitioning, or direct sector manipulation. Bypasses the filesystem layer entirely.

| Method | Description |
|--------|-------------|
| `initCardOnly(cs, mosi, miso, sck)` | Initialize card without mounting filesystem |
| `cardSizeSectors()` | Total 512-byte sectors on card |
| `readSectorRaw(sector, buffer)` | Read sector at absolute LBA |
| `writeSectorRaw(sector, buffer)` | Write sector at absolute LBA |
| `readSectorsRaw(start, count, buffer)` | Multi-block read (CMD18); returns SUCCESS (0) or negative error, not a count -- see `lastRawSectorCount()` |
| `writeSectorsRaw(start, count, buffer)` | Multi-block write (CMD25); returns SUCCESS (0) or negative error, not a count -- see `lastRawSectorCount()` |
| `lastRawSectorCount()` | Sectors validated/written by the last raw multi-sector call |
| `readCardStatusRaw()` | Send CMD13, return raw R2 response |

### SD_INCLUDE_REGISTERS - Card Register Access

For card characterization and identification. Provides raw access to CID, CSD, SCR, and OCR registers.

| Method | Description |
|--------|-------------|
| `readCIDRaw(buffer)` | Read 16-byte CID register (manufacturer, serial, etc.) |
| `readCSDRaw(buffer)` | Read 16-byte CSD register (capacity, speed, features) |
| `readSCRRaw(buffer)` | Read 8-byte SCR register (SD spec version, bus widths) |
| `getOCR()` | Get cached OCR value (voltage range, capacity status) |
| `readSDStatusRaw(buffer)` | Read 64-byte SD Status register (ACMD13) |
| `getCardMaxSpeed()` | Card's reported max speed in Hz |
| `getManufacturerID()` | Card manufacturer ID byte |
| `getReadTimeout()` | Read timeout in ms |
| `getWriteTimeout()` | The card's write timeout in ms, from its CSD (the driver's own write wait is `getBusyCeiling()`) |
| `eraseBlockSectors()` | Erase block size from the CSD, in sectors |

`readVBRRaw(buffer)`, which reads the 512-byte Volume Boot Record, belongs to `SD_INCLUDE_RAW`.

### SD_INCLUDE_SPEED - High-Speed Mode Control

For testing and enabling high-speed mode via CMD6. The driver requests a 50 MHz bus clock; the bus runs at the highest rate the system clock divides to at or under it (SPI clock = system clock / (2 x half-period), half-period a whole number of at least 4), which is 40 MHz at a 320 MHz system clock.

| Method | Description |
|--------|-------------|
| `setSPISpeed(freq)` | Set SPI clock frequency in Hz |
| `getSPIFrequency()` | Current SPI clock in Hz |
| `isHighSpeedActive()` | True while the card is in CMD6 high-speed mode (a mode, not a clock threshold) |
| `attemptHighSpeed()` | Switch the card to high speed and request a 50 MHz bus clock (the highest rate at or under it that the system clock gives), with verification; falls back on failure |
| `setHighSpeedNegotiation(mode)` | Choose `HS_AUTO`, `HS_ALWAYS` or `HS_NEVER` for the next mount (see below) |
| `highSpeedNegotiation()` | Read the current setting |
| `checkCMD6Support()` | Check if card supports CMD6 (SD version 1.10 and later) |
| `checkHighSpeedCapability()` | Query if card reports high-speed capability |
| `readSwitchStatusRaw(buffer)` | Read the 64-byte CMD6 status block in check mode; switches nothing |
| `readSwitchResultRaw(buffer)` | Ask the CMD6 switch to high speed of any card and read the 64-byte block it answers; a card that may have switched is switched back and that is confirmed (`E_IO_ERROR` when it cannot be), and the SPI clock is not raised |

`setHighSpeedNegotiation()` decides what the driver does about high speed when it mounts. Call it before `mount()`, because `unmount()` puts it back to `HS_AUTO`. It returns `SUCCESS`, or `E_INVALID_PARAM` for any other value and leaves the setting as it was.

| Mode | What it does |
|------|--------------|
| `HS_AUTO` (default) | `mount()` attempts nothing; `attemptHighSpeed()` works when you call it |
| `HS_ALWAYS` | `mount()` calls `attemptHighSpeed()`. A card that declines leaves the mount successful at the default clock; read `isHighSpeedActive()` to see whether it took |
| `HS_NEVER` | `mount()` attempts nothing, and `attemptHighSpeed()` returns `FALSE` without asking the card, with `ERROR()` left at `SUCCESS` |

```spin2
sd.setHighSpeedNegotiation(sd.HS_ALWAYS)
status := sd.mount(SD_CS, SD_MOSI, SD_MISO, SD_SCK)
```

Heat and card wear at the high-speed clock were not evaluated; if they matter to your product, check them with
your own cards and workload.

**The high-speed envelope in 2.0**
- **Opt-in.** The driver never chooses high speed. Call `attemptHighSpeed()`, or `setHighSpeedNegotiation(HS_ALWAYS)`
  before `mount()`.
- **How the switch is checked.** The driver reads a baseline of the volume's boot sector at the current speed, switches
  the card with CMD6, requests a 50 MHz clock (the bus runs at the highest rate the system clock divides to at or
  under it: 40 MHz at 320 MHz) and reads the same sector
  again, comparing every byte and the CRC. The read of a high-speed card is timed by a delay that the driver computes
  from the system clock and chooses at entry: it tries each of three candidates with the delay one system clock either
  side of it, and keeps the first that passes all three, for as long as high speed stays active. If none passes, the
  card is switched back and stays at the default clock, and `attemptHighSpeed()` returns `FALSE`. A card that
  does not support high speed, or whose clock was not validated at mount, is not asked.
- **Every switch back is confirmed.** After a failed attempt, a `setSPISpeed()` or an `unmount()` that leaves high
  speed, the driver asks the card which mode it is in. A card that does not confirm default speed is re-initialised,
  once, which puts it there. The mounted volume, the open handles and the working directories are kept, and
  command-CRC checking is put back as you had set it; the card warnings and the per-card counters start again, as
  after any initialisation. `ERROR()` keeps the failed attempt's own code unless the re-initialisation itself
  fails, when it holds that failure and the session needs `unmount()` and `mount()`.
- **What was proven.** The verified switch, the speed suite, and the high-speed integrity suite, on the cards that
  negotiate. *«TBD: burn-down — which cards the high-speed runs covered.»*
- **What it gains.** The "CMD6 High Speed mode" observation in `SD-CARD-PERFORMANCE.md` (Key Observations) says what
  the high clock gained across the cards tested, for sequential reads, single-sector reads and writes; it has no
  per-card table. *«TBD: burn-down — the measured gain per card.»*
- **What was not evaluated.** Heat and card wear at the high-speed clock.
- **Clocks.** Formal support is any system clock that supports the 25 MHz SPI rate, up to 320 MHz; internal testing
  went to 340 MHz.

### SD_INCLUDE_ADVANCED - Controls for an Out-of-Spec Card

Bounded controls a product may ship to make an uncooperative card cooperate. Every value they accept is bounded and documented, the default is the safe one, and a setting that gives up a safeguard says what it gives up: turning a CRC check off lets a block damaged on the wire through.

| Method | Description |
|--------|-------------|
| `setBusyCeiling(ms)` | Set the ceiling of the write, stop, preselect and hand-back busy waits, 2000 to 60000 ms; `start()` restores the default |
| `getBusyCeiling()` | The ceiling in force |
| `setCommandCRCChecking(enabled)` | Turn the card's own CRC checking (of our commands and of our write data) on or off |
| `commandCRCChecking()` | Whether the card's CRC checking is on |
| `setCRCValidation(enabled)` | Enable/disable the host's check of the CRC-16 the card sends with each block it reads |
| `crcValidation()` | Whether that check is on |

### SD_INCLUDE_DEBUG - Diagnostic Methods

For driver development, debugging, and regression testing. Includes CRC diagnostic getters, internal state inspection, and display utilities. The CRC counters, `getWriteDiag()` and the other readings tagged `SD_INCLUDE_HEALTH` are available in a HEALTH build too, which a product may ship; `SD_INCLUDE_DEBUG` implies it.

| Method | Description |
|--------|-------------|
| `getLastCMD13()` | Last CMD13 R2 response word |
| `getLastCMD13Error()` | Last non-zero CMD13 result |
| `getLastReceivedCRC()` | CRC-16 received from card on last read |
| `getLastCalculatedCRC()` | CRC-16 calculated from received data |
| `getLastSentCRC()` | CRC-16 sent with last write |
| `getCRCMatchCount()` | Count of reads where CRC matched |
| `getCRCMismatchCount()` | Count of reads where CRC did not match |
| `getCRCRetryCount()` | Count of CRC retries on reads |
| `getWriteCRCRetryCount()` | Count of single-block write re-sends after the card refused a block's CRC or the write command's own CRC (`SD_INCLUDE_HEALTH`) |
| `getLastReplyFault()` | The last unusual reply from the card the driver noted -- a byte with bit 7 set passed over before an R1, a read's CMD12 stop that was garbled while every sector arrived, a byte after a CMD23-counted read -- with the command, the byte, how many since the last init, and how many commands waited for a busy line first. A note by itself does not change a call's result (`SD_INCLUDE_HEALTH`) |
| `debugGetRootSec()` | Root directory sector number |
| `debugGetDataSec()` | First sector of the data region (cluster 2) |
| `debugGetDirSec()` | Current directory sector for calling cog |
| `debugGetVbrSec()` | VBR sector number |
| `debugGetFatSec()` | FAT start sector number |
| `debugGetSecPerFat()` | Sectors per FAT |
| `debugDumpRootDir()` | Print root directory entries to debug |
| `debugReadSectorSlow(sector, buffer)` | Byte-by-byte read without streamer |
| `getWriteDiag()` | Last writeSector diagnostic (returns 4 values: result_code, r1_resp, data_resp, sector_num) |
| `getWriteRejectCMD13()` | The card's CMD13 answer after the last writeSector call drew a write-error token (returns 2 values: status_check, r2_resp) |
| `debugGetReadSectorDiag(...)` | Last readSector diagnostic data (8 params) |
| `debugGetReadSectorDiagExt(...)` | Extended diagnostic data (5 params) |
| `displaySector()` | Hex dump of sector buffer |
| `displayEntry()` | Hex dump of directory entry buffer |
| `displayFAT(cluster)` | Hex dump of FAT sector for cluster |

### SD_INCLUDE_TEST_HOOKS - Fault Injection

These make sector I/O fail on purpose, so that error-handling code can be tested
against failures a healthy card will never produce. They are for the regression
suites. **Neither `SD_INCLUDE_ALL` nor `SD_INCLUDE_DEBUG` enables them** — a program
that wants them exports `SD_INCLUDE_TEST_HOOKS` by name (alongside `SD_INCLUDE_ALL` if it
uses that), so turning on every feature, or field diagnostics, never turns on a method
that corrupts your writes.

An injected failure is indistinguishable from a real one: same error code, same
cache invalidation, same diagnostic counters.

| Method | Description |
|--------|-------------|
| `setTestFailSector(sector, mode)` | Fail one named LBA. `TF_READ`, `TF_WRITE` or `TF_BOTH`, optionally OR'd with `TF_STICKY` (default is one-shot) |
| `setTestFailWriteAfter(writeIndex)` | Fail the nth subsequent `writeSector()` call -- names a write by its position in a sequence rather than by LBA |
| `getTestWriteCallCount()` | How many `writeSector()` calls have happened since arming |
| `setTestForceReadError(count)` | Inject N forced CRC mismatches on reads of any sector |
| `setTestForceWriteError(count)` | Corrupt the CRC of the next N single-block write attempts on any sector. On a card with CRC checking on, 1 is refused once and recovered by the driver's re-send; `MAX_WRITE_CRC_RETRIES` is refused every time |
| `setTestMaxClusters(max)` | Artificial cluster limit, for disk-full testing |
| `setTestMaxDirEntries(max)` | Artificial directory size limit, in entries, for testing the 65,536-entry limit |
| `getTestErrorCount()` | Count of injected test errors triggered |
| `clearTestErrors()` | Reset all injection state, leaving no residue for the next test |

A read failure fires only when the driver actually reads the sector -- a cache hit
is not a card access, so there is nothing to fail. Only the single-block paths are
injected; raw multi-block transfers (CMD18/CMD25) are not.

The same flag carries the two **destructive card operations**. These do not make an
operation fail -- they succeed, and the card's contents go with them, which is the same
reason they have no place in a shipped build. They were reachable from
`SD_INCLUDE_DEBUG` until v2.0.0.

| Method | Description |
|--------|-------------|
| `debugZeroRootSector()` | Zero the FIRST root sector only; entries in later root sectors survive and the erased entries' clusters are leaked. Run `SD_FAT32_fsck` after, or `SD_format_card` for a clean card. |
| `debugEraseBlock(start_sector)` | Erase one erase-block-sized region via CMD32/33/38. `eraseBlockSectors()` reports the size; it is a plain getter and needs no flag. Needs a mounted filesystem: after `initCardOnly()` alone it returns `E_NOT_MOUNTED` and sends nothing. |

---

## What The Driver Handles For You

The driver abstracts away all FAT32 complexity:

- **Cluster chains:** Following and allocating clusters automatically
- **FAT updates:** Maintaining both FAT copies
- **Sector buffering:** Managing the 512-byte sector buffer
- **Directory parsing:** Converting 8.3 names and navigating entries
- **Path resolution:** Walking the directory tree for absolute paths
- **Multi-cog safety:** One mailbox slot per cog, served first come, first served by a worker cog
- **Multiple file handles:** Track up to 6 open files/directories simultaneously (configurable)
- **Single-writer enforcement:** Prevent data corruption from concurrent writes
- **CRC validation:** Hardware-accelerated CRC-16 on every data block. The driver checks it on reads; on writes the card checks it, on every card that proves at mount that it enforces CRC checking, and a block it refuses is sent again

You just work with files and bytes; the driver handles the rest.
