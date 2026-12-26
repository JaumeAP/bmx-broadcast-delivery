/*
 * Copyright (C) 2026, Jaume Puig
 * All Rights Reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 *     * Redistributions of source code must retain the above copyright notice,
 *       this list of conditions and the following disclaimer.
 *     * Redistributions in binary form must reproduce the above copyright
 *       notice, this list of conditions and the following disclaimer in the
 *       documentation and/or other materials provided with the distribution.
 *     * Neither the name of the copyright holder nor the names of its
 *       contributors may be used to endorse or promote products derived
 *       from this software without specific prior written permission.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include <libMXF++/MXF.h>

using namespace std;
using namespace mxfpp;


static void print_usage(const char *cmd)
{
    fprintf(stderr, "Usage: %s <filename>\n", cmd);
    fprintf(stderr, "Add the network locators of the other file descriptors to each file descriptor in an "
                    "AS-02 version file\n");
}

static void add_network_locators(const char *filename)
{
    unique_ptr<File> file(File::openModify(filename));
    file->setMinLLen(4);

    if (!file->readHeaderPartition())
        throw MXFException("Failed to read the header partition");
    Partition &partition = file->getPartition(0);

    // read the header metadata

    mxfKey key;
    uint8_t llen;
    uint64_t len;
    file->readNextNonFillerKL(&key, &llen, &len);
    if (!HeaderMetadata::isHeaderMetadata(&key))
        throw MXFException("Missing header metadata");
    int64_t metadata_start = file->tell() - mxfKey_extlen - llen;
    int64_t metadata_end = metadata_start + partition.getHeaderByteCount();

    DataModel data_model;
    HeaderMetadata header_metadata(&data_model);
    header_metadata.read(file.get(), &partition, &key, llen, len);

    // get the file descriptors and their network locator URLs

    vector<GenericDescriptor*> descriptors;
    vector<string> urls;
    vector<SourcePackage*> packages = header_metadata.getPreface()->findFileSourcePackages();
    size_t i;
    for (i = 0; i < packages.size(); i++) {
        GenericDescriptor *descriptor = packages[i]->getDescriptor();
        vector<Locator*> locators = descriptor->getLocators();
        NetworkLocator *network_locator = dynamic_cast<NetworkLocator*>(locators.at(0));
        if (!network_locator)
            throw MXFException("Locator is not a network locator");
        descriptors.push_back(descriptor);
        urls.push_back(network_locator->getURLString());
    }

    // add the network locators

    size_t j;
    for (i = 0; i < descriptors.size(); i++) {
        for (j = 0; j < urls.size(); j++) {
            if (j == i)
                continue;
            NetworkLocator *network_locator = new NetworkLocator(&header_metadata);
            descriptors[i]->appendLocators(network_locator);
            network_locator->setURLString(urls[j]);
        }
    }

    // re-write the header metadata, using the space that was reserved for it

    file->seek(metadata_start, SEEK_SET);
    PositionFillerWriter filler_writer(metadata_end);
    header_metadata.write(file.get(), &partition, &filler_writer);
}

int main(int argc, const char **argv)
{
    if (argc != 2) {
        print_usage(argv[0]);
        return 1;
    }

    try {
        add_network_locators(argv[1]);
    } catch (const exception &ex) {
        fprintf(stderr, "%s: failed to add network locators: %s\n", argv[1], ex.what());
        return 1;
    } catch (const MXFException &ex) {
        fprintf(stderr, "%s: failed to add network locators: %s\n", argv[1], ex.getMessage().c_str());
        return 1;
    }

    return 0;
}
