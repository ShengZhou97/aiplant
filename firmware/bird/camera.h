#pragma once

namespace cam {
enum class Result { OK, NO_CAMERA, SHOOT_FAILED, UPLOAD_FAILED };
bool begin();
bool ok();
Result shootAndUpload(const char* url);
}
